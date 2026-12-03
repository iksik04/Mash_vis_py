from PySide6.QtCore import QObject, Signal, Slot

from backend import img_process as ip
from backend import json_process as js
from backend import constants as c
from backend.ref_context_session import RefContextSession
from backend.ref_context_form import RefContextForm, FormError

from controllers.app_context import AppContext
from controllers.camera_controller import CameraController
from controllers.log_controller import LogController


class RefContextController(QObject):
    """Manage live-cycle of RefContext-session.

    States:
      - idle   : no session, live-prew
      - tuning : session freezed, params are changing
      - loaded : loaded RefContext (AppContext), live-prew ;
                 first change of params turns into tuning on loaded  BGR
    """

    preview_ready = Signal(object)        # np.ndarray BGR canvas
    state_changed = Signal(str)           # "idle" | "tuning" | "loaded"
    params_applied = Signal(int, int)     # bt, ml — for LinkedIntField sync
    saved = Signal(str)                   # path json
    loaded = Signal(str)                  # path json

    IDLE = "idle"
    TUNING = "tuning"
    LOADED = "loaded"

    def __init__(self,
                 log: LogController,
                 app_ctx: AppContext,
                 camera: CameraController,
                 parent=None):
        super().__init__(parent)
        self._log = log
        self._app_ctx = app_ctx
        self._camera = camera
        self._state = self.IDLE
        self._session: RefContextSession | None = None
        self._seed_provider = None
        self._form_provider = None

    # ------------------------------------------------------------------
    @property
    def state(self) -> str:
        return self._state

    @property
    def session(self) -> RefContextSession | None:
        return self._session

    # ------------------------------------------------------------------
    def _set_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        self.state_changed.emit(state)

    # ------------------------------------------------------------------
    # Tuning
    # ------------------------------------------------------------------

    def start_tuning(self) -> None:

        if self._state == self.TUNING:
            self._log.mes("tuning already active; use cancel to stop")
            return
        if self._state == self.LOADED:
            self._log.mes("RefContext is loaded; change params to tune it")
            return
    
        frame = self._camera.last_frame
        if frame is None:
            self._log.err("no frame to freeze (camera not ready)")
            return

        try:
            session = RefContextSession(frame)
        except Exception as e:
            self._log.err(str(e))
            return

        self._camera.pause()

        # seed from form
        bt, ml = self._seed_params(session)
        try:
            session.set_params(bt, ml)
        except Exception as e:
            self._camera.resume()
            self._log.err(str(e))
            return

        self._session = session
        self._set_state(self.TUNING)
        self._render_preview(session.preview_canvas())
        self.params_applied.emit(session.bin_threshold, session.min_contour_len)
        self._log.mes(
            f"RefContext session started "
            f"(bin={session.bin_threshold}, min_len={session.min_contour_len})"
        )

    @Slot()
    def cancel(self) -> None:
        """Закрыть текущую сессию/просмотр, вернуть live, состояние IDLE.

        В LOADED загруженный контекст сбрасывается в None (ответ 2).
        В IDLE — no-op (кнопка неактивна, защита).
        """
        if self._state == self.IDLE:
            return
        prev = self._state
        self._close_session_internal(resume_live=True)
        if prev == self.LOADED:
            self._app_ctx.set_ref_context(None)

    def _seed_params(self, session: RefContextSession) -> tuple[int, int]:
        if self._seed_provider is None:
            return session.bin_threshold, session.min_contour_len
        return self._seed_provider()

    def set_seed_provider(self, provider) -> None:
        """provider() -> (bt, ml) из формы. Вызывается при старте сессии."""
        self._seed_provider = provider

    # ------------------------------------------------------------------
    # Params
    # ------------------------------------------------------------------
    def update_params(self, bt: int, ml: int) -> None:
        if self._state == self.TUNING:
            if self._session is None:
                return
            self._apply_params(bt, ml)
        elif self._state == self.LOADED:
            self._tune_loaded(bt, ml)

    def _apply_params(self, bt: int, ml: int) -> None:
        try:
            changed = self._session.set_params(bt, ml)
        except Exception as e:
            self._log.err(str(e))
            return
        if not changed:
            return
        self._render_preview(self._session.preview_canvas())

    def _tune_loaded(self, bt: int, ml: int) -> None:
        """LOADED -> tuning на сохранённом BGR."""
        ctx = self._app_ctx.ref_context
        if ctx is None:
            self._log.err("no loaded RefContext to tune")
            return
        if ctx.bgr_img is None:
            self._log.err("loaded RefContext has no bgr_img")
            return

        try:
            session = RefContextSession(ctx.bgr_img)
        except Exception as e:
            self._log.err(str(e))
            return

        try:
            session.set_params(bt, ml)
        except Exception as e:
            self._log.err(str(e))
            return

        self._camera.pause()
        self._session = session
        self._set_state(self.TUNING)
        self._render_preview(session.preview_canvas())
        self.params_applied.emit(session.bin_threshold, session.min_contour_len)

    # ------------------------------------------------------------------
    # Load
    # ------------------------------------------------------------------
    def load(self, path: str) -> None:
        try:
            ctx = js.read_ref_context(path)
        except Exception as e:
            self._log.err(str(e))
            return

        self._close_session_internal(resume_live=False)
        self._camera.pause()
        self._app_ctx.set_ref_context(ctx)
        self._app_ctx.set_ref_context_path(path) 
        self._set_state(self.LOADED)

        self._render_preview(
            ip.render_img(
                image=ctx.bgr_img,
                contours=[ctx.ext_contour],
                center=True,
            )
        )
        self.params_applied.emit(
            int(ctx.ref_low_threshold), int(ctx.min_ext_contour_length)
        )
        self.loaded.emit(path)
        self._log.mes(f"loaded RefContext <- {path}")

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------
    def save(self) -> None:
        if self._session is None:
            self._log.err(
                "save_refcontext: no active session (click 'select params' first)"
            )
            return

        # default_bt/ml
        try:
            form = self._build_form()
        except FormError as e:
            self._log.err(f"save_refcontext: {e.message} ({e.field})")
            return
        
        ctx = self._session.context
        if ctx.ext_contour is None or ctx.center is None:
            self._log.err("save_refcontext: no valid contour found (adjust threshold or min length)")
            return
        try:
            path = js.save_ref_context(
                self._session.context,
                output_dir=c.REF_CONTEXTS_DIR,
                json_name=form.json_name,
                ref_img_name=form.ref_img_name,
                ref_bin_img_name=form.ref_bin_img_name,
            )
        except Exception as e:
            self._log.err(str(e))
            return

        self._session = None
        self._camera.pause()
        self._app_ctx.set_ref_context(ctx)
        self._app_ctx.set_ref_context_path(path)
        self._set_state(self.LOADED)

        self._render_preview(
            ip.render_img(
                image=ctx.bgr_img,
                contours=[ctx.ext_contour],
                center=True,
            )
        )
        self._log.mes(f"saved RefContext -> {path}")
        self.saved.emit(path)


    def set_form_provider(self, provider) -> None:
        """provider(default_bt, default_ml) -> RefContextForm (или FormError)."""
        self._form_provider = provider

    def _build_form(self) -> RefContextForm:
        if self._form_provider is None:
            raise RuntimeError("RefContextController: form provider is not set")
        return self._form_provider(
            self._session.bin_threshold, self._session.min_contour_len
        )

    # ------------------------------------------------------------------
    # Close
    # ------------------------------------------------------------------
    def close_session(self, resume_live: bool = True) -> None:
        self._close_session_internal(resume_live=resume_live)

    def _close_session_internal(self, resume_live: bool) -> None:
        prev = self._state
        if self._session is not None:
            self._session = None
        if resume_live and prev in (self.TUNING, self.LOADED):
            self._camera.resume()
        if prev in (self.TUNING, self.LOADED):
            self._set_state(self.IDLE)

    # ------------------------------------------------------------------
    def _render_preview(self, canvas) -> None:
        self.preview_ready.emit(canvas)