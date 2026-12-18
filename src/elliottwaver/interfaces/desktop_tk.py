"""Minimal tkinter desktop interface for running analysis workflows."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Protocol

from elliottwaver.application import (
    AnalysisApplicationResult,
    AnalysisRequest,
    AnalysisStage,
    ChartDataContract,
    TimeframeAnalysisRequest,
    build_chart_data_contract,
)
from elliottwaver.bootstrap import build_csv_analysis_application
from elliottwaver.bootstrap.analysis_application_factory import build_multi_csv_analysis_application
from elliottwaver.core.market import Symbol
from elliottwaver.core.market import Timeframe as MarketTimeframe
from elliottwaver.core.shared.errors import DomainError
from elliottwaver.infrastructure.market_data import CsvMarketDataProvider
from elliottwaver.infrastructure.market_data.multi_csv_market_data_provider import (
    TIMEFRAMES,
    CsvFolderPreview,
    inspect_csv_folder,
)
from elliottwaver.interfaces.chart_tk import CandlestickChartView

if TYPE_CHECKING:
    from collections.abc import Callable


# Display order is independent of CSV selection and provider order.
_CHART_GRID_ORDER = (
    MarketTimeframe.FOUR_HOURS,
    MarketTimeframe.ONE_HOUR,
    MarketTimeframe.FIFTEEN_MINUTES,
    MarketTimeframe.FIVE_MINUTES,
)


class DesktopAnalysisView(Protocol):
    """UI contract consumed by the desktop analysis controller."""

    def prompt_csv_file(self) -> Path | None:
        """Prompt the user to pick a CSV file."""

    def set_selected_path(self, path: Path) -> None:
        """Display the currently selected CSV path."""

    def set_status(self, value: str) -> None:
        """Display status information."""

    def get_as_of_input(self) -> str:
        """Return the optional explicit UTC as_of value from the UI."""

    def set_start_enabled(self, enabled: bool) -> None:
        """Enable or disable the analysis start action."""

    def render_presentation(self, presentation: DesktopAnalysisPresentation) -> None:
        """Render a completed presentation payload."""

    def render_chart(self, chart_data: ChartDataContract) -> None:
        """Render chart data for the selected analysis timeframe."""

    def clear_chart(self) -> None:
        """Clear chart output when no chart data is available."""

    def show_error(self, message: str) -> None:
        """Display an error dialog."""

    def schedule_after(self, delay_ms: int, callback: Callable[[], None]) -> None:
        """Schedule a callback on the UI main thread."""

    def refresh(self) -> None:
        """Flush immediate visual state updates."""

    def close(self) -> None:
        """Close the underlying UI window."""


_POLL_INTERVAL_MS = 50


@dataclass(frozen=True, slots=True)
class CsvAnalysisRequestSpec:
    """Input request values derived from a candle CSV file."""

    symbol: str
    timeframe: str
    start_time: datetime
    end_time: datetime


@dataclass(frozen=True, slots=True)
class DesktopAnalysisPresentation:
    """UI-ready representation of one desktop analysis attempt."""

    status: str
    confidence: str
    result_text: str
    forecast_text: str
    projection_text: str
    error_text: str | None = None
    chart_data: ChartDataContract | None = None


@dataclass(frozen=True, slots=True)
class _AnalysisWorkerResult:
    """Thread-safe payload transferred from worker to UI thread."""

    run_id: int
    presentation: DesktopAnalysisPresentation


@dataclass(frozen=True, slots=True)
class _FourCsvSelection:
    paths: tuple[Path, ...]
    start: str
    end: str
    preview: CsvFolderPreview | None = None


def _scan_folder(folder: Path, results: queue.Queue[CsvFolderPreview | str]) -> None:
    """Only plain immutable data crosses the worker boundary."""
    try:
        results.put(inspect_csv_folder(folder))
    except (DomainError, OSError, ValueError) as error:
        details = str(error).removeprefix("Expected one CSV each for 5m, 15m, 1h and 4h. ")
        messages = {
            "CSV sources must share one symbol": "Unterschiedliche Symbole in den CSV-Dateien.",
            "CSV sources have no common nominal time interval": "Kein gemeinsamer Zeitraum.",
            "CSV sources must be distinct files": "Mehrere Einträge verweisen auf dieselbe Datei.",
            "CSV sources changed during import": "CSV-Dateien während der Prüfung geändert.",
            "Cannot read CSV sources consistently": "CSV-Dateien konnten nicht gelesen werden.",
        }
        results.put(messages.get(details, details))


@dataclass(slots=True)
class DesktopAnalysisController:
    """Orchestrates desktop analysis without touching Tk widgets from workers."""

    view: DesktopAnalysisView
    run_analysis_presentation: (
        Callable[
            [Path, datetime | None],
            DesktopAnalysisPresentation,
        ]
        | None
    ) = None
    thread_factory: Callable[..., threading.Thread] = threading.Thread
    poll_interval_ms: int = _POLL_INTERVAL_MS
    _selected_path: Path | None = field(init=False, default=None)
    _analysis_running: bool = field(init=False, default=False)
    _is_closing: bool = field(init=False, default=False)
    _run_id: int = field(init=False, default=0)
    _result_queue: queue.Queue[_AnalysisWorkerResult] = field(
        init=False,
        default_factory=queue.Queue,
    )
    _worker_thread: threading.Thread | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        if self.run_analysis_presentation is None:
            self.run_analysis_presentation = present_csv_analysis

    @property
    def analysis_running(self) -> bool:
        return self._analysis_running

    def on_select_file(self) -> None:
        selected = self.view.prompt_csv_file()
        if selected is None:
            return

        self._selected_path = selected
        self.view.set_selected_path(selected)
        self.view.set_status("Datei ausgewahlt. Analyse kann gestartet werden.")

    def on_start_analysis(self, selection: _FourCsvSelection | None = None) -> None:
        selected_path = selection if selection is not None else self._selected_path
        if selected_path is None:
            self.view.set_status("Bitte zuerst eine CSV-Datei auswahlen.")
            return

        if self._analysis_running:
            self.view.set_status("Analyse laeuft bereits.")
            return

        raw_as_of_input = self.view.get_as_of_input()
        try:
            explicit_as_of = parse_optional_utc_as_of(raw_as_of_input)
        except ValueError as error:
            self._apply_presentation(build_invalid_as_of_presentation(raw_as_of_input))
            self.view.set_status("Ungueltiger as_of-Wert.")
            self.view.show_error(str(error))
            return

        self._analysis_running = True
        self._run_id += 1
        active_run_id = self._run_id
        self.view.set_status("Analyse lauft...")
        self.view.set_start_enabled(False)
        self.view.refresh()

        self._worker_thread = self.thread_factory(
            target=self._analysis_worker,
            args=(active_run_id, selected_path, explicit_as_of),
            name=f"analysis-worker-{active_run_id}",
            daemon=True,
        )
        self._worker_thread.start()
        self._schedule_queue_poll(active_run_id)

    def on_close(self) -> None:
        self._is_closing = True
        self._analysis_running = False
        self.view.close()

    def _analysis_worker(
        self, run_id: int, csv_path: Path | _FourCsvSelection, as_of: datetime | None
    ) -> None:
        analyzer = self.run_analysis_presentation
        if analyzer is None:
            message = "run_analysis_presentation is not configured"
            raise RuntimeError(message)

        try:
            if isinstance(csv_path, _FourCsvSelection):
                presentation = present_csv_analysis(csv_path, as_of)
            else:
                presentation = analyzer(csv_path, as_of)
        except (DomainError, OSError, ValueError) as error:
            presentation = DesktopAnalysisPresentation(
                status="Analyse fehlgeschlagen",
                confidence="-",
                result_text="",
                forecast_text="",
                projection_text="",
                error_text=human_readable_error(error),
            )

        self._result_queue.put(
            _AnalysisWorkerResult(
                run_id=run_id,
                presentation=presentation,
            )
        )

    def _schedule_queue_poll(self, run_id: int) -> None:
        if self._is_closing:
            return
        self.view.schedule_after(self.poll_interval_ms, lambda: self._poll_queue(run_id))

    def _poll_queue(self, run_id: int) -> None:
        if self._is_closing:
            return

        try:
            result = self._result_queue.get_nowait()
        except queue.Empty:
            if self._analysis_running:
                self._schedule_queue_poll(run_id)
            return

        if result.run_id != run_id:
            if self._analysis_running:
                self._schedule_queue_poll(run_id)
            return

        self._analysis_running = False
        self._worker_thread = None
        self._apply_presentation(result.presentation)

    def _apply_presentation(self, presentation: DesktopAnalysisPresentation) -> None:
        if self._is_closing:
            return

        self.view.render_presentation(presentation)
        if presentation.chart_data is None:
            self.view.clear_chart()
        else:
            self.view.render_chart(presentation.chart_data)

        if presentation.error_text is not None:
            self.view.show_error(presentation.error_text)

        self.view.set_start_enabled(True)


class AnalysisDesktopTkApp:
    """Simple desktop UI around AnalysisApplication."""

    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._root.title("ElliottWaver  |  Chart-Cockpit")
        self._root.geometry("1240x860")
        self._root.minsize(900, 640)

        self._status_var = tk.StringVar(value="Bereit")
        self._path_var = tk.StringVar(value="Keine Datei ausgewahlt")
        self._multi_paths: tuple[Path, ...] = ()
        self._start_var = tk.StringVar()
        self._end_var = tk.StringVar()
        self._as_of_var = tk.StringVar(value="")
        self._confidence_var = tk.StringVar(value="-")
        self._folder: Path | None = None
        self._preview: CsvFolderPreview | None = None
        self._generation = 0
        self._manual: set[str] = set()
        self._filling = False
        self._times = {"Von": self._start_var, "Bis": self._end_var, "as_of": self._as_of_var}
        self._controller = DesktopAnalysisController(view=self)
        self._root.protocol("WM_DELETE_WINDOW", self._controller.on_close)

        self._build_layout()
        for name, variable in self._times.items():
            variable.trace_add("write", self._watch_time(name))
        self._analyze_button.state(["disabled"])

    def _build_layout(self) -> None:
        frame = ttk.Frame(self._root, padding=12)
        frame.grid(row=0, column=0, sticky="nsew")

        self._root.columnconfigure(0, weight=1)
        self._root.rowconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(5, weight=1)

        self._build_sources(frame)
        self._range_entries: list[ttk.Entry] = []
        times = ttk.Frame(frame)
        times.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        ttk.Label(times, text="UTC · ISO 8601").grid(row=0, column=0)
        for index, (label, variable) in enumerate(
            (("Von", self._start_var), ("Bis", self._end_var), ("as_of", self._as_of_var))
        ):
            column = 2 * index + 1
            ttk.Label(times, text=label).grid(row=0, column=column, padx=(12, 4))
            times.columnconfigure(column + 1, weight=1)
            entry = ttk.Entry(times, textvariable=variable, width=20)
            entry.grid(row=0, column=column + 1, sticky="ew")
            if variable is self._as_of_var:
                self._cutoff_entry = entry
            else:
                entry.state(["disabled"])
                self._range_entries.append(entry)

        self._analyze_button = ttk.Button(
            frame,
            text="Analyse starten",
            command=self._start_analysis,
        )
        self._analyze_button.grid(
            row=2,
            column=0,
            columnspan=3,
            sticky="ew",
            pady=(10, 10),
        )

        ttk.Label(frame, text="Status:").grid(row=3, column=0, sticky="w")
        ttk.Label(frame, textvariable=self._status_var).grid(
            row=3,
            column=1,
            columnspan=2,
            sticky="w",
            padx=(8, 0),
        )

        ttk.Label(frame, text="Confidence:").grid(row=4, column=0, sticky="w", pady=(8, 0))
        ttk.Label(frame, textvariable=self._confidence_var).grid(
            row=4,
            column=1,
            columnspan=2,
            sticky="w",
            padx=(8, 0),
            pady=(8, 0),
        )

        self._content_pane = ttk.Panedwindow(frame, orient=tk.VERTICAL)
        self._content_pane.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(10, 0))

        analysis_panel = ttk.Frame(self._content_pane)
        analysis_panel.rowconfigure(1, weight=1)
        self._result_text = self._output(analysis_panel, 0, "Ergebnis")
        self._forecast_text = self._output(analysis_panel, 1, "Forecast")
        self._projection_text = self._output(analysis_panel, 2, "Fibonacci-Projektionen")

        chart_panel = ttk.Frame(self._content_pane)
        for axis in range(2):
            chart_panel.columnconfigure(axis, weight=1, uniform="charts")
            chart_panel.rowconfigure(axis, weight=1, uniform="charts")
        self._charts: dict[str, CandlestickChartView] = {}
        for index, timeframe in enumerate(_CHART_GRID_ORDER):
            view = CandlestickChartView(chart_panel, timeframe=timeframe.value)
            row, column = divmod(index, 2)
            view.grid(row=row, column=column, sticky="nsew", padx=3, pady=4)
            self._charts[timeframe.value] = view

        self._content_pane.add(analysis_panel, weight=0)
        self._content_pane.add(chart_panel, weight=1)
        self._build_preview(frame)

    def _build_sources(self, frame: ttk.Frame) -> None:
        ttk.Label(frame, text="Quelle:").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self._path_var, state="readonly").grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(8, 8),
        )
        sources = ttk.Frame(frame)
        sources.grid(row=0, column=2)
        self._single_button = ttk.Button(sources, text="Einzeldatei", command=self._select_file)
        self._single_button.grid(row=0, column=0)
        self._multi_button = ttk.Button(sources, text="4 CSV auswählen", command=self._select_four)
        self._multi_button.grid(row=0, column=1, padx=(6, 0))

        self._folder_button = ttk.Button(
            sources, text="Ordner auswählen", command=self._select_folder
        )
        self._folder_button.grid(row=0, column=2, padx=(6, 0))

    def _build_preview(self, frame: ttk.Frame) -> None:
        self._preview_panel = ttk.LabelFrame(frame, text=" Importvorschau ", padding=16)
        self._preview_panel.columnconfigure(0, weight=1)
        self._summary = tk.StringVar()
        tk.Label(
            self._preview_panel,
            textvariable=self._summary,
            font="TkHeadingFont",
            background="#192434",
            foreground="#ecf6ff",
            padx=12,
            pady=10,
            anchor="w",
            wraplength=760,
        ).grid(row=0, column=0, sticky="ew")
        self._files = ttk.Treeview(
            self._preview_panel,
            columns=("frame", "name"),
            show="headings",
            height=4,
            selectmode="none",
        )
        self._files.heading("frame", text="Zeitrahmen", anchor="w")
        self._files.heading("name", text="CSV-Datei", anchor="w")
        self._files.column("frame", width=130, stretch=False)
        self._files.grid(row=1, column=0, sticky="ew", pady=(12, 8))
        self._files.tag_configure("alternate", background="#e6eef5", foreground="#14263a")
        self._coverage = tk.StringVar()
        ttk.Label(
            self._preview_panel, textvariable=self._coverage, wraplength=800, justify="left"
        ).grid(row=2, column=0, sticky="w")
        self._hint = tk.StringVar()
        ttk.Label(
            self._preview_panel, textvariable=self._hint, wraplength=800, foreground="#245479"
        ).grid(row=3, column=0, sticky="w", pady=8)
        self._preview_panel.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(10, 0))
        self._preview_panel.grid_remove()

    @staticmethod
    def _output(panel: ttk.Frame, column: int, title: str) -> tk.Text:
        panel.columnconfigure(column, weight=1, uniform="outputs")
        ttk.Label(panel, text=title).grid(row=0, column=column, sticky="w")
        output = tk.Text(panel, width=1, height=3, wrap="word", state="disabled")
        output.grid(row=1, column=column, sticky="nsew", padx=3)
        return output

    def _watch_time(self, name: str) -> Callable[..., None]:
        def changed(*_args: str) -> None:
            if not self._filling:
                self._manual.add(name)
                if self._preview is not None and not self._controller.analysis_running:
                    self._validate_times()

        return changed

    def _fill_times(self, values: tuple[str, str, str]) -> None:
        self._filling = True
        try:
            for (name, variable), value in zip(self._times.items(), values, strict=True):
                if name not in self._manual:
                    variable.set(value)
        finally:
            self._filling = False

    def _leave_folder(self) -> None:
        self._generation += 1
        self._folder = None
        self._preview = None
        self._preview_panel.grid_remove()
        self._content_pane.grid()
        self._fill_times(("", "", ""))
        self._analyze_button.state(["!disabled"])

    def _select_folder(self) -> None:
        selected = filedialog.askdirectory(title="Ordner mit lokalen CSV-Dateien", mustexist=True)
        if not selected:
            return
        self._leave_folder()
        self._folder = Path(selected)
        self._multi_paths = ()
        self._path_var.set(selected)
        self._reset_output()
        self._analyze_button.state(["disabled"])
        self._content_pane.grid_remove()
        self._preview_panel.grid()
        for item in self._files.get_children():
            self._files.delete(item)
        self._summary.set("CSV-Dateien werden geprüft ...")
        self._coverage.set("")
        self._hint.set("")
        self.set_status("Metadaten und nominale Zeitabdeckung werden geprüft ...")
        for entry in self._range_entries:
            entry.state(["!disabled"])
        results: queue.Queue[CsvFolderPreview | str] = queue.Queue()
        threading.Thread(
            target=_scan_folder, args=(self._folder, results), name="csv-preview", daemon=True
        ).start()
        self._poll_preview(self._generation, results)

    def _poll_preview(self, generation: int, results: queue.Queue[CsvFolderPreview | str]) -> None:
        if generation != self._generation:
            return
        try:
            result = results.get_nowait()
        except queue.Empty:
            self.schedule_after(_POLL_INTERVAL_MS, lambda: self._poll_preview(generation, results))
            return
        if isinstance(result, str):
            self._summary.set("Import nicht möglich")
            self._coverage.set(result)
            self.set_status("Bitte CSV-Quellen prüfen und Ordner erneut auswählen.")
            return
        self._preview = result
        self._multi_paths = result.paths
        self._summary.set(f"{result.symbol.value}   ·   Vier Zeitrahmen erkannt")
        for index, (frame, path) in enumerate(zip(TIMEFRAMES, result.paths, strict=True)):
            self._files.insert(
                "", "end", values=(frame.value, path.name), tags=("alternate",) if index % 2 else ()
            )
        first = _format_utc_datetime(result.intervals[0][0])
        last = _format_utc_datetime(result.intervals[-1][1])
        gaps = len(result.intervals) - 1
        self._coverage.set(
            f"Gemeinsame nominale Abdeckung (UTC)   {first} bis {last}   ·   Lücken: {gaps}\n"
            "Keine bestätigte Verfügbarkeit. Der Start berücksichtigt frühere Kerzenöffnungen."
        )
        if gaps:
            gap_start, gap_end = result.intervals[0][1], result.intervals[1][0]
            self._coverage.set(
                self._coverage.get() + f"\nErste Lücke: {_format_utc_datetime(gap_start)} bis "
                f"{_format_utc_datetime(gap_end)}"
            )
        self._fill_times((_format_utc_datetime(result.suggested_start), last, last))
        self._validate_times()

    def _validate_times(self) -> bool:
        preview = self._preview
        if preview is None:
            return False
        manual = ", ".join(name for name in self._times if name in self._manual)
        self._hint.set(
            f"Vorschlag für as_of: {_format_utc_datetime(preview.intervals[-1][1])}"
            + (
                f"   ·   Manuell beibehalten: {manual}"
                if manual
                else "   ·   Alle Zeiten editierbar"
            )
        )
        try:
            _selection_range(self._selection(), parse_optional_utc_as_of(self.get_as_of_input()))
        except (ValueError, DomainError) as error:
            self.set_status(str(error))
            self._analyze_button.state(["disabled"])
            return False
        self.set_status("Auswahl gültig. Zeiten prüfen und Analyse starten.")
        self._analyze_button.state(["!disabled"])
        return True

    def _selection(self) -> _FourCsvSelection:
        return _FourCsvSelection(
            self._multi_paths, self._start_var.get(), self._end_var.get(), self._preview
        )

    def _select_file(self) -> None:
        self._controller.on_select_file()

    def _select_four(self) -> None:
        paths = filedialog.askopenfilenames(
            title="5m, 15m, 1h und 4h auswählen", filetypes=(("CSV", "*.csv"),)
        )
        if not paths:
            return
        if len(paths) != len(TIMEFRAMES):
            self.show_error("Bitte genau vier CSV-Dateien auswählen (5m, 15m, 1h, 4h).")
            return
        self._leave_folder()
        self._multi_paths = tuple(Path(path) for path in paths)
        self._path_var.set("  ·  ".join(path.name for path in self._multi_paths))
        for entry in self._range_entries:
            entry.state(["!disabled"])
        self._reset_output()
        self.set_status("Von, Bis und as_of erforderlich · Beispiel 2026-01-01T08:00:00Z")

    def _start_analysis(self) -> None:
        if self._controller.analysis_running:
            return
        if self._folder is not None and not self._validate_times():
            return
        selection = self._selection() if self._multi_paths else None
        self._reset_output()
        self._controller.on_start_analysis(selection)

    def prompt_csv_file(self) -> Path | None:
        selected = filedialog.askopenfilename(
            title="CSV fur Analyse auswahlen",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if not selected:
            return None
        return Path(selected)

    def set_selected_path(self, path: Path) -> None:
        self._leave_folder()
        self._multi_paths = ()
        for entry in self._range_entries:
            entry.state(["disabled"])
        self._reset_output()
        self._path_var.set(str(path))

    def _reset_output(self) -> None:
        self.clear_chart()
        self._confidence_var.set("-")
        for output in (self._result_text, self._forecast_text, self._projection_text):
            self._set_text(output, "")

    def set_status(self, value: str) -> None:
        self._status_var.set(value)

    def get_as_of_input(self) -> str:
        return self._as_of_var.get().strip()

    def set_start_enabled(self, enabled: bool) -> None:
        for button in (
            self._analyze_button,
            self._single_button,
            self._multi_button,
            self._folder_button,
        ):
            button.state(["!disabled" if enabled else "disabled"])

        self._cutoff_entry.state(["!disabled" if enabled else "disabled"])
        if self._multi_paths:
            for entry in self._range_entries:
                entry.state(["!disabled" if enabled else "disabled"])
        if enabled and self._folder is not None and self._preview is None:
            self._analyze_button.state(["disabled"])

    def render_presentation(self, presentation: DesktopAnalysisPresentation) -> None:
        if self._folder is not None:
            if presentation.error_text:
                self._preview = None
                self._summary.set("Analyse fehlgeschlagen · Ordner erneut auswählen")
                self._coverage.set(presentation.error_text)
                self._hint.set("")
                self._content_pane.grid_remove()
                self._preview_panel.grid()
            else:
                self._preview_panel.grid_remove()
                self._content_pane.grid()
        self._status_var.set(presentation.status)
        self._confidence_var.set(presentation.confidence)
        self._set_text(self._result_text, presentation.result_text)
        self._set_text(self._forecast_text, presentation.forecast_text)
        self._set_text(self._projection_text, presentation.projection_text)

    def show_error(self, message: str) -> None:
        messagebox.showerror("Analysefehler", message)

    def render_chart(self, chart_data: ChartDataContract) -> None:
        available = {item.timeframe: i for i, item in enumerate(chart_data.timeframe_data)}
        # A single-file analysis can also use timeframes outside the four-CSV set.
        if len(available) == 1 and available.keys().isdisjoint(self._charts):
            available = {TIMEFRAMES[0].value: 0}
        for slot, view in self._charts.items():
            if slot in available:
                view.render_contract(chart_data, timeframe_index=available[slot])
            else:
                view.clear()

    def clear_chart(self) -> None:
        for view in self._charts.values():
            view.clear()

    def schedule_after(self, delay_ms: int, callback: Callable[[], None]) -> None:
        self._root.after(delay_ms, callback)

    def refresh(self) -> None:
        self._root.update_idletasks()

    def close(self) -> None:
        self._generation += 1
        self._root.destroy()

    @staticmethod
    def _set_text(widget: tk.Text, value: str) -> None:
        widget.config(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert("1.0", value)
        widget.config(state="disabled")


def infer_request_spec_from_csv(csv_path: Path) -> CsvAnalysisRequestSpec:
    """Infer a minimal analysis request from CSV metadata columns."""
    provider = CsvMarketDataProvider(csv_path=csv_path)
    spec = provider.infer_request_spec()

    return CsvAnalysisRequestSpec(
        symbol=spec.symbol.value,
        timeframe=spec.timeframe.value,
        start_time=spec.start_time,
        end_time=spec.end_time,
    )


def run_analysis_from_csv(
    csv_path: Path,
    as_of: datetime | None = None,
) -> AnalysisApplicationResult:
    """Run analysis and forecast for one CSV file using AnalysisApplication only."""

    provider = CsvMarketDataProvider(csv_path=csv_path)
    inferred = provider.infer_request_spec()
    spec = CsvAnalysisRequestSpec(
        symbol=inferred.symbol.value,
        timeframe=inferred.timeframe.value,
        start_time=inferred.start_time,
        end_time=inferred.end_time,
    )
    app = build_csv_analysis_application(csv_path=csv_path, market_data_provider=provider)
    request = build_analysis_request(spec, as_of=as_of)
    return app.run_with_optional_forecast(request)


def _selection_range(
    selection: _FourCsvSelection, as_of: datetime | None
) -> tuple[datetime, datetime, datetime]:
    try:
        start = parse_optional_utc_as_of(selection.start)
        end = parse_optional_utc_as_of(selection.end)
    except ValueError as error:
        message = "Von und Bis müssen UTC-Zeitpunkte im ISO-8601-Format sein."
        raise ValueError(message) from error
    if start is None or end is None or as_of is None:
        message = "Vier CSV-Dateien erfordern Von, Bis und as_of in UTC."
        raise ValueError(message)
    if selection.preview is not None:
        if selection.paths != selection.preview.paths:
            message = "Die Auswahl stimmt nicht mit der Vorschau überein."
            raise ValueError(message)
        if start >= end:
            message = "Von muss vor Bis liegen."
            raise ValueError(message)
        selection.preview.require_overlap(start, end)
    return start, end, as_of


def _run_four_csv(
    selection: _FourCsvSelection, as_of: datetime | None
) -> AnalysisApplicationResult:
    start, end, as_of = _selection_range(selection, as_of)
    if selection.preview is not None:
        selection.preview.require_unchanged()
    app, request = build_multi_csv_analysis_application(
        csv_paths=selection.paths, start_time=start, end_time=end, as_of=as_of
    )
    if selection.preview is not None:
        selection.preview.require_unchanged()
    return app.run_with_optional_forecast(request)


def present_csv_analysis(
    csv_path: Path | _FourCsvSelection,
    as_of: datetime | None = None,
) -> DesktopAnalysisPresentation:
    """Run the CSV analysis flow and return a UI-ready presentation model."""

    try:
        if isinstance(csv_path, _FourCsvSelection):
            result = _run_four_csv(csv_path, as_of)
        else:
            result = run_analysis_from_csv(csv_path, as_of=as_of)
    except (DomainError, OSError, ValueError) as error:
        message = human_readable_error(error)
        return DesktopAnalysisPresentation(
            status="Analyse fehlgeschlagen",
            confidence="-",
            result_text="",
            forecast_text="",
            projection_text="",
            error_text=message,
        )

    result_text = format_analysis_overview(result, requested_as_of=as_of)
    confidence_text, forecast_text, projection_text = format_analysis_result(result)
    try:
        chart_data = build_chart_data_contract(result)
    except (DomainError, OSError, ValueError):
        chart_data = None

    status = "Analyse abgeschlossen"
    if result.analysis.stage is not AnalysisStage.COMPLETED:
        status = "Analyse abgeschlossen - Teilergebnisse verfuegbar"
        confidence_text = "-"
        forecast_text = "Forecast nicht verfugbar - keine gueltige Elliott-Wellenstruktur."
        projection_text = "Keine Fibonacci-Projektionen verfugbar."

    return DesktopAnalysisPresentation(
        status=status,
        confidence=confidence_text,
        result_text=result_text,
        forecast_text=forecast_text,
        projection_text=projection_text,
        error_text=None,
        chart_data=chart_data,
    )


def build_invalid_as_of_presentation(raw_as_of_input: str) -> DesktopAnalysisPresentation:
    """Build a deterministic UI reset payload for invalid as_of input."""

    normalized = raw_as_of_input.strip() or "(leer)"
    result_text = "\n".join(
        (
            "Analysemodus: Kausal (ungueltiges as_of)",
            f"Angefragtes as_of (Rohwert): {normalized}",
            "Effektives as_of (UTC): unbekannt - Verfugbarkeit nicht bestaetigt",
            "Verfugbarkeitsmetadaten: fehlen oder nicht pruefbar (ungueltiges as_of).",
        )
    )

    return DesktopAnalysisPresentation(
        status="Analyseauftrag ungueltig",
        confidence="-",
        result_text=result_text,
        forecast_text="Forecast nicht verfugbar - ungueltiges as_of.",
        projection_text="Keine Fibonacci-Projektionen verfugbar.",
        error_text=None,
        chart_data=None,
    )


def build_analysis_request(
    spec: CsvAnalysisRequestSpec,
    *,
    as_of: datetime | None = None,
) -> AnalysisRequest:
    """Build an AnalysisRequest from inferred CSV metadata."""

    symbol = Symbol(spec.symbol)
    timeframe = MarketTimeframe.parse(spec.timeframe)
    timeframe_request = TimeframeAnalysisRequest(
        symbol=symbol,
        timeframe=timeframe,
        start_time=spec.start_time,
        end_time=spec.end_time,
        as_of=as_of,
    )
    return AnalysisRequest(
        symbol=symbol,
        timeframe_requests=(timeframe_request,),
        start_time=spec.start_time,
        end_time=spec.end_time,
        as_of=as_of,
    )


def format_analysis_result(result: AnalysisApplicationResult) -> tuple[str, str, str]:
    """Build display strings for confidence, forecast, and projections."""

    forecast = result.forecast

    confidence_text = "-"
    if forecast.primary_scenario is not None:
        confidence_text = f"{forecast.overall_confidence}%"

    if forecast.primary_scenario is None:
        forecast_text = "Kein Forecast verfugbar."
    else:
        lines = [
            f"Szenario: {forecast.primary_scenario.scenario_type.value}",
            f"Erwartete Welle: {forecast.primary_scenario.expected_next_wave}",
        ]
        lines.extend(f"- {entry}" for entry in forecast.primary_scenario.reasoning)
        if forecast.alternative_scenarios:
            lines.append("")
            lines.append("Alternative Szenarien:")
            lines.extend(
                f"- {scenario.scenario_type.value}: {scenario.expected_next_wave}"
                for scenario in forecast.alternative_scenarios
            )
        forecast_text = "\n".join(lines)

    if not forecast.projections:
        projection_text = "Keine Fibonacci-Projektionen verfugbar."
    else:
        projection_text = "\n".join(
            f"{projection.level.ratio} -> {projection.price.value} ({projection.direction.value})"
            for projection in forecast.projections
        )

    return confidence_text, forecast_text, projection_text


def format_analysis_overview(
    result: AnalysisApplicationResult,
    *,
    requested_as_of: datetime | None = None,
) -> str:
    """Build a compact analysis summary for the desktop result area."""

    analysis = result.analysis
    lines = [
        f"Stage: {analysis.stage.value}",
        f"Symbol: {analysis.metadata.symbol.value}",
        "Timeframes angefragt: "
        + ", ".join(timeframe.value for timeframe in analysis.metadata.requested_timeframes),
        "Timeframes verarbeitet: "
        + (
            ", ".join(timeframe.value for timeframe in analysis.metadata.processed_timeframes)
            if analysis.metadata.processed_timeframes
            else "-"
        ),
    ]

    if requested_as_of is None:
        lines.append("Analysemodus: Legacy (ohne as_of)")
        lines.append(
            "Legacy-Hinweis: Support/Resistance-Zonen sind geometrisch; "
            "zeitliche Bestaetigung ist nicht nachgewiesen."
        )
    else:
        lines.append("Analysemodus: Kausal (explizites as_of)")
        lines.append(f"Angefragtes as_of (UTC): {_format_utc_datetime(requested_as_of)}")
    lines.extend(_effective_as_of_lines(result, requested_as_of=requested_as_of))

    if requested_as_of is not None:
        lines.append(
            "Kausalmodus-Hinweis: Candlestick-Patterns zeigen je nach Verfugbarkeit "
            "confirmed/pending/unknown; Support/Resistance-Zonen bleiben geometrisch, "
            "werden im Kausalmodus aber nur mit zeitlich bestaetigter Verfugbarkeit "
            "gemass EP16-Vertrag angezeigt. Fehlende Verfugbarkeitsmetadaten werden "
            "als unbestaetigt markiert. Keine systemweite Kausalitaetsbehauptung."
        )

    if analysis.issues:
        lines.append("Issues:")
        lines.extend(f"- {issue.issue_code}: {issue.message}" for issue in analysis.issues)
    else:
        lines.append("Issues: keine")

    for timeframe_result in analysis.timeframe_results:
        if timeframe_result.causal_output_scope_note is None:
            continue
        lines.append(
            "Kausalmodus-Hinweis "
            f"({timeframe_result.timeframe.value}): {timeframe_result.causal_output_scope_note}"
        )

    return "\n".join(lines)


def parse_optional_utc_as_of(raw_value: str) -> datetime | None:
    """Parse optional explicit as_of input and require UTC timezone awareness."""

    normalized = raw_value.strip()
    if not normalized:
        return None

    if normalized.endswith(("Z", "z")):
        normalized = f"{normalized[:-1]}+00:00"

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as error:
        message = "as_of muss ISO-8601 UTC sein (z. B. 2026-07-21T10:00:00Z)."
        raise ValueError(message) from error

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        message = "as_of muss timezone-aware sein und UTC verwenden."
        raise ValueError(message)

    if parsed.utcoffset() != UTC.utcoffset(None):
        message = "as_of muss UTC sein (+00:00 oder Z)."
        raise ValueError(message)

    return parsed.astimezone(UTC)


def _format_utc_datetime(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _effective_as_of_lines(
    result: AnalysisApplicationResult,
    *,
    requested_as_of: datetime | None,
) -> list[str]:
    analysis = result.analysis
    effective_values = tuple(
        timeframe_result.effective_as_of for timeframe_result in analysis.timeframe_results
    )
    known_effective_values = tuple(value for value in effective_values if value is not None)
    if not known_effective_values:
        if requested_as_of is None:
            return []
        return ["Effektives as_of (UTC): unbekannt - Verfugbarkeit nicht bestaetigt"]

    distinct_effective_values = tuple(dict.fromkeys(known_effective_values))
    if len(distinct_effective_values) == 1:
        return [f"Effektives as_of (UTC): {_format_utc_datetime(distinct_effective_values[0])}"]

    lines = ["Effektives as_of je Timeframe (UTC):"]
    for timeframe_result in analysis.timeframe_results:
        if timeframe_result.effective_as_of is None:
            lines.append(f"- {timeframe_result.timeframe.value}: unbekannt")
            continue
        lines.append(
            "- "
            f"{timeframe_result.timeframe.value}: "
            f"{_format_utc_datetime(timeframe_result.effective_as_of)}"
        )
    return lines


def human_readable_error(error: Exception) -> str:
    """Map low-level failures to concise user-facing error text."""

    details = str(error)
    if "analysis must be completed before forecast generation" in details:
        return (
            "Analyse lieferte noch keinen abgeschlossenen Forecast. "
            "Bitte CSV-Daten und Timeframe prufen oder mit vollstandigem "
            "Swing-Input erneut starten."
        )

    return (
        "Analyse konnte nicht ausgefuhrt werden. "
        f"Details: {error}. Bitte CSV-Format, Symbol, Timeframe und UTC-Zeitstempel prufen."
    )


def launch_analysis_desktop() -> None:
    """Start the tkinter desktop UI."""

    root = tk.Tk()
    AnalysisDesktopTkApp(root)
    root.mainloop()
