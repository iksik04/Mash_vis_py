# ROI Settings Module — Implementation Spec

> **Назначение документа.** Это самодостаточное описание задачи и плана реализации модуля настроек ROI для проекта `iksik04-mash_vis_py`. Документ содержит весь необходимый контекст (архитектура, существующий код, принятые решения, вопросы и ответы) и пошаговый план с кодом. Если вы начинаете новый чат — прочитайте этот документ целиком, он заменяет предыдущую переписку.

---

## 0. Краткое резюме задачи

Дописать модуль `settings` в существующем PySide6-приложении. Уже реализован механизм настройки/сохранения/загрузки `RefContext` (бинаризация + главный контур). Требуется добавить управление ROI:

1. ROI добавляются только при активном `RefContext` в `AppContext`.
2. Для каждого ROI — экземпляр `SingleROI`.
3. `MultiROI` (контейнер ROI + ссылка на `RefContext`) — один на приложение, как `AppContext`. Создаётся перед сохранением или после загрузки. `SingleROI` редактируются и без `MultiROI`.
4. `RefContext` может сохраняться отдельно от `MultiROI`.
5. Кнопка `addROI` создаёт `SingleROI` с уникальным именем (`roi_0`, `roi_1`…). Пользователь может менять имя. Изменение полей LineEdit перестраивает `SingleROI`.
6. При `addROI` в `main_img` запускается интерактивный редактор (порт `roi_selector` на Qt). Параметры дублируются из редактора в LineEdit в реальном времени (на каждый mouse-move). Изменение LineEdit перестраивает ROI в редакторе (по `editingFinished`/Enter).
7. Режим редактирования: клик по `ROISettingsWidget` → selection = имя этого ROI; `cancelROI_btn` → selection = None. Не более одного выбранного.
8. `deleteROI` удаляет выбранный `ROISettingsWidget` + `SingleROI`. `copyROI` создаёт копии с другим именем.
9. Нет выбранного → все ROI синие. Выбранный → голубой (жёлтый в нашей палитре `c.YELLOW`), остальные синие. Виджет выбранного — тёмно-синий фон.
10. ROI можно выбрать кликом по нему в `main_img`.
11. `roi_selector` переписывается под Qt (eventFilter + cv2-overlay через `PreviewView`).

Дополнительно (по уточнениям):

- По кнопкам `select_OCR_params_btn` / `select_contour_params_btn` (toggle) появляются доп. поля и превью обработки прямо в `main_img`. Toggle взаимоисключающие.
- OCR-превью — синхронно (как в `setROI_OCRbinThereshold`).

---

## 1. Структура проекта

```
iksik04-mash_vis_py/
├── README.md
├── main.py
├── tests.py
├── backend/
│   ├── constants.py
│   ├── geometry.py
│   ├── img_process.py
│   ├── json_process.py
│   ├── ocr.py
│   ├── forms/
│   │   ├── __init__.py
│   │   └── ref_context_form.py
│   ├── operation/
│   │   ├── process.py
│   │   ├── settings.py
│   │   ├── validation.py
│   │   └── visualize.py
│   ├── roi/
│   │   ├── roi.py
│   │   └── roi_selector.py
│   ├── sessions/
│   │   └── ref_context_session.py
│   └── workers/
│       └── camera_worker.py
├── controllers/
│   ├── __init__.py
│   ├── app_context.py
│   ├── camera_controller.py
│   ├── log_controller.py
│   └── ref_context_controller.py
├── frontend/
│   ├── __init__.py
│   ├── qt_image.py
│   └── widgets/
│       ├── linked_int_field.py
│       ├── log_panel.py
│       └── preview_view.py
└── GUI/
    ├── main_wind.py
    ├── ROI_settings_widget.py
    ├── ui_main_wind.ui
    ├── ui_ROI_settings_widget.ui
    └── py/
        ├── MainWindow.py
        └── ROISettingsWidget.py
```

**Ключевые модули (уже существуют):**

- `backend/roi/roi.py` — `SingleROI`, `MultiROI` (dataclass).
- `backend/roi/roi_selector.py` — OpenCV-селектор `select_rotated_roi`, `select_single_roi`, `select_roi_simple`.
- `backend/json_process.py` — `save_ref_context`/`read_ref_context`, `save_MultiROI`/`read_MultiROI` (v2).
- `backend/img_process.py` — `RefImgContext`, `render_img`, `extract_main_contour`, `extract_contours_from_bgr`, `pick_main_contour`, `OCR_imgPreprocess`, `_render_roi_contours`.
- `backend/geometry.py` — `rot_matrix`, `rect_corners`, `side_midpoints`, `corner_to_center`, `center_to_corner`, `normalize_angle_deg`.
- `backend/sessions/ref_context_session.py` — `RefContextSession`.
- `backend/forms/ref_context_form.py` — `RefContextForm`, `FormError`.
- `controllers/app_context.py` — `AppContext` (пока только `ref_context`).
- `controllers/ref_context_controller.py` — `RefContextController`.
- `controllers/camera_controller.py` — `CameraController`.
- `controllers/log_controller.py` — `LogController`.
- `frontend/qt_image.py` — `cv2qt_img`, `scale_pixmap`.
- `frontend/widgets/preview_view.py` — `PreviewView` (тонкая обёртка над `QLabel`).
- `frontend/widgets/linked_int_field.py` — `LinkedIntField`, `LinkedIntFieldRegistry`.
- `GUI/py/MainWindow.py` — `MainWindow`.
- `GUI/py/ROISettingsWidget.py` — пустая обёртка `ROISettingsWidget` (только `setupUi`).

---

## 2. Существующий код (релевантные фрагменты)

### 2.1. `backend/roi/roi.py`

```python
@dataclass
class SingleROI:
    name: str
    offset: tuple                    # (dx, dy) относительно reference.center
    width: float
    height: float
    rotation_angle: float = 0.0
    OCR_allowlist: str = ""
    main_contour: np.ndarray | None = None
    ocr_bin_threshold: int | None = None
    cont_bin_threshold: int | None = None
    min_ext_cont_len: float | None = None

    def roi_center_at(self, ref_center, delta_angle=0.0): ...
    def corners_at(self, ref_center, delta_angle=0.0):
        # -> (corners int32, roi_center, R_roi)
    def extract(self, frame, ref_center, delta_angle=0.0): ...
    def render(self, frame, ref_center, delta_angle=0.0,
               name=None, color=c.BLUE, width=c.ROI_LINE_WIDTH): ...
    def compute_contours(self, patch, ref_low_threshold): ...

@dataclass
class MultiROI:
    reference: RefImgContext
    rois: dict = field(default_factory=dict)

    def add(self, roi, replace=False): ...      # KeyError на дубль
    def remove(self, name): ...
    def get(self, name): ...
    def render_all(self, frame, ref_center, delta_angle=0.0,
                   color=c.BLUE, width=c.ROI_LINE_WIDTH): ...
    def extract_all(self, frame, ref_center, delta_angle=0.0): ...
    def set_contour(self, name, contour): ...
```

### 2.2. `backend/json_process.py` (MultiROI-часть)

```python
def save_MultiROI(multi_roi, reference_context_path: str,
                  output_dir=c.REF_ROIS_DIR,
                  json_name=c.MULTIROI_JSON_NAME,
                  version=2) -> str:
    # требует os.path.isfile(reference_context_path), иначе FileNotFoundError
    # пишет: version, reference_context_file (rel path), rois[]
    # roi: name, offset, width, height, rotation_angle,
    #      validation.data {ocr_allowlist, main_contour},
    #      validation.params {ocr_bin_threshold, cont_bin_threshold, min_ext_cont_len}

def read_MultiROI(json_path, expected_version=2) -> MultiROI:
    # читает reference_context_file, вызывает read_ref_context,
    # строит MultiROI(reference=...), add() для каждого roi
    # НЕ возвращает путь к контексту
```

**Важно:** `read_MultiROI` резолвит путь к контексту внутри, но наружу его не отдаёт. В `ROIController.load` путь резолвим вручную (см. §6).

### 2.3. `backend/constants.py` (нужные)

```python
REF_CONTEXTS_DIR = <root>/presets/ref_contexts
REF_ROIS_DIR     = <root>/presets/ref_ROIs
REF_CONTEXT_JSON_NAME = "Ref_img_context.json"
MULTIROI_JSON_NAME    = "MultiROI_context.json"
REF_CONTEXT_JSON_PATH = REF_CONTEXTS_DIR / REF_CONTEXT_JSON_NAME
MULTIROI_JSON_PATH    = REF_ROIS_DIR / MULTIROI_JSON_NAME

GREEN=(0,255,0); BLUE=(255,0,0); RED=(0,0,255); YELLOW=(0,255,255)
ROI_LINE_WIDTH = 1
MIN_EXT_CONTOUR_LENGTH = 50
MIN_ROI_CONTOUR_LENGTH = 50
ROI_CONTOUR_MIN_LEN_RANGE = 5000
REF_CONTEXT_BIN_THRESHOLD = 127
REF_CONTEXT_MIN_CONTOUR_LEN = 500
BT_MIN=0; BT_MAX=255; ML_MIN=0; ML_MAX=10**9
```

### 2.4. `backend/img_process.py` (нужное)

```python
@dataclass
class RefImgContext:
    bgr_img: np.ndarray
    ref_low_threshold: int
    min_ext_contour_length: float
    bin_img: np.ndarray | None = None
    ext_contour: np.ndarray | None = None
    center: tuple | None = None
    def build_ref_context(self): ...

def render_img(image, contours=None, rectangle=False, center=False,
               contour_color=c.GREEN, contour_width=c.CONTOUR_LINE_WIDTH,
               rect_color=c.GREEN, rect_width=c.RECT_LINE_WIDTH,
               center_color=c.GREEN, center_size=None,
               center_width=c.CENTER_LINE_WIDTH): ...

def extract_contours_from_bgr(bgr_img, low_threshold, min_length):
    # -> (contours, bin_img)

def pick_main_contour(contours, patch_w, patch_h): ...

def OCR_imgPreprocess(img, ocr_bin_threshold, min_side=100, debug=False): ...

def _render_roi_contours(patch, contours, main_cnt, name, thr, min_len, scale=5): ...
```

### 2.5. `backend/geometry.py` (нужное)

```python
def rot_matrix(angle_rad): ...
def rot_matrix_deg(angle_deg): ...
def rect_corners(cx, cy, w, h, angle_rad):
    # -> ndarray (4,2) TL,TR,BR,BL
def side_midpoints(corners):
    # -> ndarray (4,2) top,right,bottom,left
def corner_to_center(x0, y0, w, h, angle_rad): ...
def center_to_corner(cx, cy, w, h, angle_rad): ...
def normalize_angle_deg(angle):   # -> (-180, 180], NaN passes
```

### 2.6. `backend/roi/roi_selector.py` — логика для порта в Qt

Ключевое (портируется 1:1):

- `_hit_test(mouse, corners, mids, handle_radius)` → `(kind, idx)`: `'corner'`/`'rotate'`/`'move'`/`None`.
- `_snapshot_drag(kind, idx, wx, wy)` — сохраняет `drag_start`, `drag_center`, `drag_size`, `drag_angle`, `corner_sign`.
- Ветки в `on_mouse`:

  - `move`: `state.cx/cy = drag_center + (wx-wx0, wy-wy0)`.
  - `rotate`: `angle = atan2(wy-dcy, wx-dcx) + pi/2`.
  - `corner`: фиксирует противоположный угол, пересчитывает center/w/h через `R.T @ (target - opp)`.
- Zoom: `screen = world*zoom + pan`; zoom-towards-cursor; `zoom_min=1.0`, `zoom_max=10.0`, `zoom_step=1.1`; на `zoom==1.0` pan сбрасывается в 0.
- `_effective_handle_radius(w, h) = min(10, max(2, min(w,h)*0.25))`.
- `_MIN_SIZE = 10.0`.

### 2.7. `backend/operation/settings.py` — референсные функции

- `setRefContext(...)` — интерактивный OpenCV-цикл: бинаризация → `RefImgContext` → `js.save_ref_context` → `MultiROI(reference)` → цикл `select_single_roi` → `js.save_MultiROI`.
- `setROIcontours(json_path, output_dir, json_name)` — для каждого ROI: `roi.extract(ref.bgr_img, ref.center, delta_angle=0)`, trackbar `cont_bin_threshold` + `min_ext_cont_len`, `ip.extract_contours_from_bgr`, `ip.pick_main_contour`, `_render_roi_contours`, `_resize_for_preview`. Сохраняет `roi.cont_bin_threshold`, `roi.min_ext_cont_len`, `roi.main_contour` (локальный контур 0..w, 0..h).
- `setROI_OCRbinThereshold(json_path, ...)` — для каждого ROI: `getTextFromImg(patch, ocr_bin_threshold=thr, allowlist=allowlist, debug=True)` → `_render_ocr_preview(prep_img, text)`. Сохраняет `roi.ocr_bin_threshold`, `roi.OCR_allowlist`.
- Приватные хелперы для превью: `_resize_for_preview(img)` (fit width ≤1000, height ≤ `c.CAM_HEIGHT/2`), `_render_roi_contours` (уже в `img_process`), `_render_ocr_preview(prep_img, text)`.

### 2.8. `frontend/qt_image.py`

```python
def cv2qt_img(frame) -> QPixmap: ...   # BGR→RGB / gray→Grayscale8
def scale_pixmap(pixmap, size) -> QPixmap:
    return pixmap.scaled(size, KeepAspectRatio, SmoothTransformation)
```

### 2.9. `frontend/widgets/preview_view.py` (текущий)

```python
class PreviewView:
    def __init__(self, label: QLabel):
        self._label = label
    def set_frame(self, frame):
        pixmap = cv2qt_img(frame)
        self._label.setPixmap(scale_pixmap(pixmap, self._label.size()))
```

### 2.10. `controllers/app_context.py` (текущий)

```python
class AppContext(QObject):
    ref_context_changed = Signal(object)
    def __init__(self, parent=None):
        super().__init__(parent)
        self._ref_context = None
    @property
    def ref_context(self): return self._ref_context
    def set_ref_context(self, ctx):
        self._ref_context = ctx
        self.ref_context_changed.emit(ctx)
```

### 2.11. `controllers/ref_context_controller.py` (текущий, ключевое)

- `start_tuning()` — freeze `camera.last_frame`, `RefContextSession`, `camera.pause()`, state=TUNING.
- `cancel()` — закрыть сессию, resume live; в LOADED → `app_ctx.set_ref_context(None)`.
- `update_params(bt, ml)` — TUNING → `_apply_params`; LOADED → `_tune_loaded` (BGR из `ctx.bgr_img`).
- `load(path)` — `js.read_ref_context`, pause камеры, `set_ref_context(ctx)`, state=LOADED, `preview_ready.emit(render_img(ctx.bin_img, [ctx.ext_contour], center=True))`.
- `save()` — `RefContextForm` → `js.save_ref_context`, `set_ref_context(ctx)`, `saved.emit(path)`, `close_session(resume_live=True)`.
- Сигналы: `preview_ready(object)`, `state_changed(str)`, `params_applied(int,int)`, `saved(str)`, `loaded(str)`.

### 2.12. `GUI/py/MainWindow.py` (текущий)

- `_preview = PreviewView(ui.main_img)`.
- `_camera.frame_ready.connect(self._preview.set_frame)`.
- `_fields = LinkedIntFieldRegistry` — `bin_threshold`, `min_contour_len`.
- `_app_ctx = AppContext(self)`.
- `_ref_ctrl = RefContextController(log, app_ctx, camera)`.
- `_ref_ctrl.preview_ready.connect(self._preview.set_frame)`.
- `_ref_ctrl.loaded.connect(_on_ref_loaded)`.
- Заглушки: `_on_add_roi` (создаёт пустой `ROISettingsWidget`), `_on_copy_roi`/`_on_delete_roi`/`_on_save_roi` — `todo`-логи.
- `loadROIs_btn` **не подключён**; `cancelROI_btn` есть в UI, но **не подключён**.
- `closeEvent` — `camera.stop()`.

### 2.13. `GUI/ui_ROI_settings_widget.ui` → `ROI_settings_widget.py` (текущий)

Поля: `roi_name_edit`, `ROI_offset_x_edit`, `ROI_offset_y_edit`, `ROI_width_edit`, `ROI_heigth_edit` (sic), `ROI_angle_edit`. Кнопки: `select_OCR_params_btn`, `select_contour_params_btn` (пока не checkable). **Нет** полей `ROI_validation_string_edit`, `ROI_OCR_bin_thereshold_edit`, `ROI_contours_bin_thereshold_edit`.

### 2.14. `GUI/ui_main_wind.ui` (ключевые виджеты)

- `main_img: QLabel` — превью.
- `scrollAreaWidgetContents_2` + `verticalLayout_8` + `verticalSpacer` — контейнер для `ROISettingsWidget`.
- `ROIs_filename_edit: QLineEdit` — имя JSON для MultiROI.
- `addROI_btn`, `copyROI_btn`, `delROI_btn`, `saveROI_btn`, `loadROIs_btn`, `cancelROI_btn`.
- Вкладки: `RefContext_page_btn`/`ROIs_page_btn` → `RefContext_ROI_stacked`.

---

## 3. Принятые решения (вопросы и ответы)

| # | Вопрос | Решение |
| --- | --- | --- |
| 1 | Формат хранения | Два файла: `RefContext` → `REF_CONTEXTS_DIR/Ref_img_context.json`; `MultiROI` → `REF_ROIS_DIR/MultiROI_context.json` (имя из `ROIs_filename_edit`). `save_MultiROI` требует уже сохранённый контекст. |
| 2 | Что хранить в ROI | Только геометрия + `main_contour` (не пересчитывать) + validation (allowlist, пороги, min_len). |
| 3 | Загрузка ROI без контекста | Нельзя. `read_MultiROI` сам грузит контекст; если файла нет — `FileNotFoundError`. |
| 4 | Отдельное окно для редактора | Не нужно. Интерактив поверх `main_img`. |
| 5 | Zoom/pan | Нужен, как в исходном `roi_selector` (колесо — zoom к курсору, pan только через zoom-towards-cursor). |
| 6 | Клик по виджету | `mousePressEvent` на самом `ROISettingsWidget`. Сброс selection — только `cancelROI_btn`. Виджет выбранного — тёмно-синий фон (`#1565C0`). |
| 7 | Приоритет клика | Клик по невыбранному ROI → select + начать drag. Drag ручек — только для выбранного. |
| 8 | Синхронизация LineEdit ↔ редактор | Overlay → LineEdit: на каждый mouse-move (без emit, модель уже обновлена). LineEdit → overlay: `editingFinished`/Enter (как `LinkedIntField`). |
| 9 | Валидация полей | Только float. Угол нормализуется `normalize_angle_deg` → `(-180, 180]`. Мин/макс нет. |
| 10 | Имя ROI | Пустое → `roi_N` (первый свободный). Копия → `<name>_1`, `_2`… Уникальность при `editingFinished` через `ROIController.rename`. |
| 11 | Владелец MultiROI | `AppContext.multi_roi`; управляет `ROIController`. |
| 12 | `saveRefContext_btn` vs `saveROI_btn` | Два файла. `saveROI_btn` без сохранённого контекста → ошибка в лог («save RefContext first»). Автосохранения нет. |
| 13 | `loadROIs_btn` | Грузит и `RefContext` (через `read_MultiROI`). |
| 14 | Сброс при смене контекста | Да, чистим ROI и виджеты (в `set_ref_context(None)`). |
| 15 | На чём рисуются ROI | На `bgr_img` контекста + контур, `delta_angle=0`. |
| 16 | `delta_angle` (поворот кадра) | Не трогаем — этап валидации. |
| A | Структура `backend/roi/` | `roi.py`, `roi_selector.py` (без `__init__.py`). |
| B | Вопрос 12 после анализа | Два файла, `saveROI_btn` требует сохранённый контекст. |
| C | `ROIs_filename_edit` | Это `json_name` для `save_MultiROI` (путь = `REF_ROIS_DIR`). |
| D | Путь контекста | Добавить `AppContext.ref_context_path: str \ |
| E | Selection | `SingleROI \ |
| F | Overlay | `PreviewView` хранит `last_frame`, `scale`, `offset`; `ROIController.render_overlay(canvas)` → `set_frame`. Интерактив — `eventFilter` на `main_img`. Zoom/pan как в исходнике. |
| G | Синхронизация | LineEdit → модель: `editingFinished`. Overlay → LineEdit: на каждый move. |
| H | Доп. поля | Правим `.ui` (панели `ocr_params_panel`, `contour_params_panel`, скрытые). Превью — в `main_img` (подмена canvas), toggle. |
| I | Уникальность имени | При вводе (`editingFinished` → `rename`). |
| J | Overlay на чём | `bgr_img` + контур. |
| K | Сброс при смене контекста | Да. |
| L | `addROI` в TUNING | Нет — только при активном контексте в `AppContext` (LOADED). |

**Мелочи (подтверждены):**

1. `PreviewView.last_frame` хранит **базовый** canvas (без ROI). Overlay накладывается в `_show_canvas` каждый раз.
2. Toggle OCR/contour взаимоисключающие (`_active_preview: str | None`).
3. `ROIs_filename_edit` — `json_name` для `save_MultiROI`.
4. `cancelROI_btn` → только `select(None)`.
5. `loadROIs_btn` → `QFileDialog` в `REF_ROIS_DIR`, `*.json`.
6. OCR-превью синхронно.

---

## 4. Итоговая архитектура

### 4.1. `AppContext` (расширить)

```python
class AppContext(QObject):
    ref_context_changed = Signal(object)       # RefImgContext | None
    multi_roi_changed = Signal(object)         # MultiROI | None
    ref_context_path_changed = Signal(object)  # str | None

    self._ref_context = None
    self._multi_roi = None
    self._ref_context_path = None

    def set_ref_context(self, ctx):
        self._ref_context = ctx
        if ctx is None:
            self.set_multi_roi(None)
            self.set_ref_context_path(None)
        self.ref_context_changed.emit(ctx)

    def set_multi_roi(self, mr): self._multi_roi = mr; self.multi_roi_changed.emit(mr)
    def set_ref_context_path(self, p): self._ref_context_path = p; self.ref_context_path_changed.emit(p)
```

### 4.2. `ROIController` (новый, `controllers/roi_controller.py`)

```python
class ROIController(QObject):
    rois_changed       = Signal()            # перерисовать overlay
    selection_changed  = Signal(object)      # SingleROI | None
    roi_added          = Signal(object)      # SingleROI
    roi_removed        = Signal(str)
    roi_renamed        = Signal(str, str)    # old, new
    roi_params_changed = Signal(object)      # SingleROI
    saved              = Signal(str)
    loaded             = Signal(str)

    self._rois: dict[str, SingleROI]
    self._selected: str | None

    # helpers: _require_context, _free_name(base), _next_default_name()
    # CRUD: add_roi, remove_roi, copy_roi, rename, select
    # geom: update_geometry(name, *, offset, width, height, rotation_angle)
    # val:  update_validation(name, *, ocr_allowlist, ocr_bin_threshold,
    #                         cont_bin_threshold, min_ext_cont_len, main_contour)
    # render: render_overlay(canvas) -> np.ndarray  (выбранный — c.YELLOW, остальные c.BLUE)
    # IO: save(json_name) -> str | None; load(path) -> None
```

### 4.3. `RoiEditor` (новый, `frontend/widgets/roi_editor.py`)

`QObject` + `eventFilter` на `main_img`. Порядок: `PreviewView.widget_to_image` → обратный zoom/pan → image-space.

```python
class RoiEditor(QObject):
    geometry_dragged = Signal(str, dict)   # name, {offset, width, height, rotation_angle}
    roi_clicked      = Signal(str)
    # eventFilter: MouseButtonPress/Move/Release/Wheel
    # _to_image / _to_view (zoom/pan как в roi_selector)
    # _hit_test / _snapshot_drag / ветки move/rotate/corner — порт 1:1
```

При drag → `geometry_dragged.emit(name, {...})` на каждый move. Клик по невыбранному → `roi_clicked.emit(name)` + начать drag.

### 4.4. `PreviewView` (расширить)

```python
class PreviewView:
    self._frame: np.ndarray | None       # БАЗОВЫЙ (без ROI)
    self._pixmap: QPixmap | None
    self._scale: float
    self._offset: tuple[float, float]    # letterbox offset в пикселях виджета

    last_frame (property)
    scale (property), offset (property)
    set_frame(frame) → _render()
    _render() → пересчитать scale/offset из scale_pixmap
    widget_to_image(pos) -> (x, y)
    image_to_widget(pt) -> QPointF
```

### 4.5. `ROISettingsWidget` (переписать `GUI/py/ROISettingsWidget.py`)

Сигналы: `selected(str)`, `geometry_changed(str, dict)`, `name_changed(str, str)`, `ocr_params_toggled(str, bool)`, `contour_params_toggled(str, bool)`, `validation_changed(str, dict)`.

Методы: `set_roi(roi)`, `apply_geometry(**kw)` (без emit), `set_selected(on)`, `_on_*`.

### 4.6. `MainWindow` (правки)

```python
self._roi_ctrl = ROIController(self._log_ctrl, self._app_ctx, parent=self)
self._widgets: dict[str, ROISettingsWidget] = {}
self._roi_editor = RoiEditor(self.ui.main_img, self._preview, parent=self)
self._roi_editor.set_controller(self._roi_ctrl)
self._active_preview: str | None = None   # "ocr" | "contour" | None
self._active_preview_name: str | None = None

# сигналы
roi_ctrl.roi_added → _on_roi_added (создать виджет)
roi_ctrl.roi_removed → _on_roi_removed
roi_ctrl.roi_renamed → _on_roi_renamed
roi_ctrl.rois_changed → _on_rois_changed → _show_canvas(_base_canvas())
roi_ctrl.selection_changed → _on_selection_changed (подсветка виджетов + перерисовка)
roi_ctrl.loaded → _on_rois_loaded (пересоздать виджеты, ROIs_filename_edit)
roi_ctrl.saved → _on_rois_saved

roi_editor.geometry_dragged → _on_geometry_dragged
roi_editor.roi_clicked → _roi_ctrl.select

# кнопки
addROI_btn → _on_add_roi → _roi_ctrl.add_roi()
copyROI_btn → _on_copy_roi → _roi_ctrl.copy_roi(selected)
delROI_btn → _on_delete_roi → _roi_ctrl.remove_roi(selected)
saveROI_btn → _on_save_roi → _roi_ctrl.save(ROIs_filename_edit.text())
loadROIs_btn → _on_load_rois → QFileDialog → _roi_ctrl.load(path)
cancelROI_btn → _roi_ctrl.select(None)

# камера: вместо прямого connect(self._preview.set_frame) — _on_camera_frame
def _on_camera_frame(self, frame):
    if self._app_ctx.ref_context is not None: return
    self._preview.set_frame(frame)

# единая точка отрисовки
def _base_canvas(self):
    ctx = self._app_ctx.ref_context
    if ctx is None: return None
    return ip.render_img(image=ctx.bgr_img, contours=[ctx.ext_contour], center=True)

def _show_canvas(self, canvas):
    if canvas is None: return
    if self._roi_ctrl.rois:
        canvas = self._roi_ctrl.render_overlay(canvas)
    self._preview.set_frame(canvas)
```

`_ref_ctrl.preview_ready` → `_show_canvas` (не `_preview.set_frame`). `eventFilter` на `main_img` для `Resize` → `self._preview._render()`.

### 4.7. `RefContextController` (правки)

- `save()`: после `js.save_ref_context` → `self._app_ctx.set_ref_context_path(path)`.
- `load()`: `self._app_ctx.set_ref_context_path(path)`; рендерить **`ctx.bgr_img`** (не `bin_img`).
- `_tune_loaded`: базовый canvas для overlay всегда строится в `MainWindow._base_canvas()` из `ctx.bgr_img` — менять не нужно.

---

## 5. Правка `.ui` — пошагово

Файл `GUI/ui_ROI_settings_widget.ui`, Qt Designer:

1. `select_OCR_params_btn` → `checkable = true`. То же для `select_contour_params_btn`.
2. После `widget_7` (select_OCR + label_8) вставить `QWidget ocr_params_panel` с `QHBoxLayout` + два `QLineEdit`:

   - `ROI_validation_string_edit` (placeholder «allowlist»)
   - `ROI_OCR_bin_thereshold_edit` (placeholder «ocr bin thr»)
3. После `widget_8` (select_contour + label_9) вставить `QWidget contour_params_panel` + `QHBoxLayout` + `QLineEdit ROI_contours_bin_thereshold_edit` (placeholder «cont bin thr»).
4. У обеих панелей снять `visible` (скрыты по умолчанию).
5. Перекомпилировать: `pyside6-uic GUI/ui_ROI_settings_widget.ui -o GUI/ROI_settings_widget.py` (в шапке файла `Qt User Interface Compiler version 6.12.0`).
6. В `ROISettingsWidget.__init__` после `setupUi` продублировать `setVisible(False)`.

---

## 6. Полный код новых/изменённых файлов

### 6.1. `controllers/app_context.py`

```python
from PySide6.QtCore import QObject, Signal

from backend.img_process import RefImgContext
from backend.roi.roi import MultiROI

class AppContext(QObject):
    """Active RefContext + MultiROI + path to the context JSON."""

    ref_context_changed = Signal(object)       # RefImgContext | None
    multi_roi_changed = Signal(object)         # MultiROI | None
    ref_context_path_changed = Signal(object)  # str | None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ref_context: RefImgContext | None = None
        self._multi_roi: MultiROI | None = None
        self._ref_context_path: str | None = None

    @property
    def ref_context(self) -> RefImgContext | None:
        return self._ref_context

    @property
    def multi_roi(self) -> MultiROI | None:
        return self._multi_roi

    @property
    def ref_context_path(self) -> str | None:
        return self._ref_context_path

    def set_ref_context(self, ctx: RefImgContext | None) -> None:
        self._ref_context = ctx
        if ctx is None:
            self.set_multi_roi(None)
            self.set_ref_context_path(None)
        self.ref_context_changed.emit(ctx)

    def set_multi_roi(self, mr: MultiROI | None) -> None:
        self._multi_roi = mr
        self.multi_roi_changed.emit(mr)

    def set_ref_context_path(self, p: str | None) -> None:
        self._ref_context_path = p
        self.ref_context_path_changed.emit(p)
```

### 6.2. `controllers/ref_context_controller.py` (патч)

В `save()`:

```python
        self._app_ctx.set_ref_context(self._session.context)
        self._app_ctx.set_ref_context_path(path)          # <-- добавить
```

В `load()`:

```python
        self._app_ctx.set_ref_context(ctx)
        self._app_ctx.set_ref_context_path(path)          # <-- добавить
        self._set_state(self.LOADED)
        self._render_preview(
            ip.render_img(
                image=ctx.bgr_img,                        # <-- было ctx.bin_img
                contours=[ctx.ext_contour],
                center=True,
            )
        )
```

### 6.3. `controllers/roi_controller.py`

```python
import os
import json

import numpy as np
import cv2
from PySide6.QtCore import QObject, Signal

from backend import constants as c
from backend import json_process as js
from backend.roi.roi import SingleROI, MultiROI
from backend.geometry import normalize_angle_deg, side_midpoints

from controllers.app_context import AppContext
from controllers.log_controller import LogController

def _draw_handles(vis, roi: SingleROI, ref_center, handle_r=10.0, rot_r=8.0):
    """Ручки выбранного ROI в image-space (canvas — BGR)."""
    corners, _, _ = roi.corners_at(ref_center, delta_angle=0.0)
    corners = np.asarray(corners, np.float32)
    mids = side_midpoints(corners)
    for pt in corners:
        cv2.circle(vis, (int(round(pt[0])), int(round(pt[1]))),
                   int(round(handle_r)), c.YELLOW, c.ROI_LINE_WIDTH)
    cv2.circle(vis, (int(round(mids[0][0])), int(round(mids[0][1]))),
               int(round(rot_r)), c.YELLOW, c.ROI_LINE_WIDTH)
    center = corners.mean(axis=0)
    cv2.drawMarker(vis, (int(round(center[0])), int(round(center[1]))),
                   c.YELLOW, cv2.MARKER_CROSS, 14, c.ROI_LINE_WIDTH)
    return vis

class ROIController(QObject):
    rois_changed       = Signal()
    selection_changed  = Signal(object)
    roi_added          = Signal(object)
    roi_removed        = Signal(str)
    roi_renamed        = Signal(str, str)
    roi_params_changed = Signal(object)
    saved              = Signal(str)
    loaded             = Signal(str)

    def __init__(self, log: LogController, app_ctx: AppContext, parent=None):
        super().__init__(parent)
        self._log = log
        self._app_ctx = app_ctx
        self._rois: dict[str, SingleROI] = {}
        self._selected: str | None = None

    @property
    def rois(self) -> dict[str, SingleROI]:
        return self._rois

    @property
    def selected(self) -> SingleROI | None:
        return self._rois.get(self._selected) if self._selected else None

    def _require_context(self) -> bool:
        if self._app_ctx.ref_context is None:
            self._log.err("ROI operation: no active RefContext")
            return False
        return True

    def _free_name(self, base: str) -> str:
        if base not in self._rois:
            return base
        i = 1
        while f"{base}_{i}" in self._rois:
            i += 1
        return f"{base}_{i}"

    def _next_default_name(self) -> str:
        i = 0
        while f"roi_{i}" in self._rois:
            i += 1
        return f"roi_{i}"

    def add_roi(self) -> SingleROI | None:
        if not self._require_context():
            return None
        ctx = self._app_ctx.ref_context
        h, w = ctx.bgr_img.shape[:2]
        roi = SingleROI(
            name=self._next_default_name(),
            offset=(0.0, 0.0),
            width=w / 4.0, height=h / 4.0,
            rotation_angle=0.0,
            OCR_allowlist="",
        )
        self._rois[roi.name] = roi
        self._log.mes(f"ROI added: {roi.name}")
        self.roi_added.emit(roi)
        self.rois_changed.emit()
        self.select(roi.name)
        return roi

    def remove_roi(self, name: str) -> None:
        if name not in self._rois:
            return
        del self._rois[name]
        if self._selected == name:
            self.select(None)
        self._log.mes(f"ROI removed: {name}")
        self.roi_removed.emit(name)
        self.rois_changed.emit()

    def copy_roi(self, name: str) -> SingleROI | None:
        src = self._rois.get(name)
        if src is None:
            self._log.err(f"copy_roi: '{name}' not found")
            return None
        new_name = self._free_name(name)
        roi = SingleROI(
            name=new_name, offset=src.offset,
            width=src.width, height=src.height,
            rotation_angle=src.rotation_angle,
            OCR_allowlist=src.OCR_allowlist,
            ocr_bin_threshold=src.ocr_bin_threshold,
            cont_bin_threshold=src.cont_bin_threshold,
            min_ext_cont_len=src.min_ext_cont_len,
            main_contour=None if src.main_contour is None else src.main_contour.copy(),
        )
        self._rois[new_name] = roi
        self._log.mes(f"ROI copied: {name} -> {new_name}")
        self.roi_added.emit(roi)
        self.rois_changed.emit()
        self.select(new_name)
        return roi

    def rename(self, old: str, new: str) -> bool:
        new = (new or "").strip()
        if not new:
            return False
        if new == old:
            return True
        if new in self._rois:
            self._log.err(f"rename: '{new}' already exists")
            return False
        roi = self._rois.pop(old, None)
        if roi is None:
            return False
        roi.name = new
        self._rois[new] = roi
        if self._selected == old:
            self._selected = new
        self.roi_renamed.emit(old, new)
        self.rois_changed.emit()
        return True

    def update_geometry(self, name, *, offset=None, width=None, height=None,
                        rotation_angle=None) -> bool:
        roi = self._rois.get(name)
        if roi is None:
            return False
        if offset is not None:
            roi.offset = (float(offset[0]), float(offset[1]))
        if width is not None:
            roi.width = float(width)
        if height is not None:
            roi.height = float(height)
        if rotation_angle is not None:
            roi.rotation_angle = float(normalize_angle_deg(rotation_angle))
        self.rois_changed.emit()
        return True

    def update_validation(self, name, *, ocr_allowlist=None,
                          ocr_bin_threshold=None, cont_bin_threshold=None,
                          min_ext_cont_len=None, main_contour=...) -> bool:
        roi = self._rois.get(name)
        if roi is None:
            return False
        if ocr_allowlist is not None:
            roi.OCR_allowlist = str(ocr_allowlist)
        if ocr_bin_threshold is not None:
            roi.ocr_bin_threshold = None if ocr_bin_threshold is ... else int(ocr_bin_threshold)
        if cont_bin_threshold is not None:
            roi.cont_bin_threshold = None if cont_bin_threshold is ... else int(cont_bin_threshold)
        if min_ext_cont_len is not None:
            roi.min_ext_cont_len = None if min_ext_cont_len is ... else float(min_ext_cont_len)
        if main_contour is not ...:
            roi.main_contour = main_contour
        self.roi_params_changed.emit(roi)
        return True

    def select(self, name: str | None) -> None:
        if name is not None and name not in self._rois:
            return
        if name == self._selected:
            return
        self._selected = name
        self.selection_changed.emit(self.selected)
        self.rois_changed.emit()

    def render_overlay(self, canvas: np.ndarray) -> np.ndarray:
        ctx = self._app_ctx.ref_context
        if ctx is None or ctx.center is None:
            return canvas
        vis = canvas
        for name, roi in self._rois.items():
            selected = (name == self._selected)
            color = c.YELLOW if selected else c.BLUE
            vis = roi.render(vis, ref_center=ctx.center, delta_angle=0.0,
                             color=color, width=c.ROI_LINE_WIDTH)
            if selected:
                vis = _draw_handles(vis, roi, ctx.center)
        return vis

    def save(self, json_name: str) -> str | None:
        if not self._require_context():
            return None
        ref_path = self._app_ctx.ref_context_path
        if not ref_path or not os.path.isfile(ref_path):
            self._log.err("save ROI: save RefContext first (no context file on disk)")
            return None
        multi = MultiROI(reference=self._app_ctx.ref_context)
        for r in self._rois.values():
            multi.add(r)
        try:
            path = js.save_MultiROI(
                multi, reference_context_path=ref_path,
                output_dir=c.REF_ROIS_DIR,
                json_name=json_name or c.MULTIROI_JSON_NAME,
                version=2,
            )
        except Exception as e:
            self._log.err(str(e))
            return None
        self._app_ctx.set_multi_roi(multi)
        self._log.mes(f"MultiROI saved -> {path}")
        self.saved.emit(path)
        return path

    def load(self, path: str) -> None:
        try:
            multi = js.read_MultiROI(path, expected_version=2)
        except Exception as e:
            self._log.err(str(e))
            return
        try:
            data = js._read_json(path)
            rc = data.get("reference_context_file", "")
            base = os.path.dirname(os.path.abspath(path))
            ref_ctx_path = rc if os.path.isabs(rc) else os.path.normpath(os.path.join(base, rc))
        except Exception as e:
            self._log.err(f"load ROI: cannot resolve reference context path: {e}")
            return
        self._app_ctx.set_ref_context(multi.reference)
        self._app_ctx.set_ref_context_path(ref_ctx_path)
        self._app_ctx.set_multi_roi(multi)
        self._rois = dict(multi.rois)
        self._selected = None
        self._log.mes(f"MultiROI loaded <- {path} ({len(self._rois)} ROI)")
        self.loaded.emit(path)
        self.rois_changed.emit()
```

### 6.4. `frontend/widgets/preview_view.py`

```python
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel

from frontend.qt_image import cv2qt_img, scale_pixmap

class PreviewView:
    def __init__(self, label: QLabel):
        self._label = label
        self._frame: np.ndarray | None = None
        self._pixmap: QPixmap | None = None
        self._scale = 1.0
        self._offset = (0.0, 0.0)

    @property
    def last_frame(self): return self._frame
    @property
    def scale(self): return self._scale
    @property
    def offset(self): return self._offset

    def set_frame(self, frame: np.ndarray) -> None:
        if frame is None:
            return
        self._frame = frame.copy()
        self._pixmap = cv2qt_img(self._frame)
        self._render()

    def _render(self):
        if self._pixmap is None:
            return
        lbl_size = self._label.size()
        scaled = scale_pixmap(self._pixmap, lbl_size)
        iw, ih = self._pixmap.width(), self._pixmap.height()
        sw, sh = scaled.width(), scaled.height()
        self._scale = sw / iw if iw else 1.0
        self._offset = ((lbl_size.width() - sw) / 2.0,
                        (lbl_size.height() - sh) / 2.0)
        self._label.setPixmap(scaled)

    def widget_to_image(self, pos) -> tuple[float, float]:
        x = (pos.x() - self._offset[0]) / self._scale
        y = (pos.y() - self._offset[1]) / self._scale
        return x, y

    def image_to_widget(self, pt) -> QPointF:
        x = pt[0] * self._scale + self._offset[0]
        y = pt[1] * self._scale + self._offset[1]
        return QPointF(x, y)
```

### 6.5. `frontend/widgets/roi_editor.py`

```python
import numpy as np
from PySide6.QtCore import QObject, QEvent, Qt, Signal

from backend.geometry import (rot_matrix, rect_corners, side_midpoints,
                              normalize_angle_deg)
from frontend.widgets.preview_view import PreviewView

_HANDLE_RADIUS = 10
_ROT_HANDLE_RADIUS = 8
_MIN_SIZE = 10.0

def _dist(p, q):
    return float(np.hypot(p[0] - q[0], p[1] - q[1]))

def _effective_handle_radius(w, h):
    return float(min(_HANDLE_RADIUS, max(2.0, min(w, h) * 0.25)))

def _hit_test(mouse, corners, mids, handle_radius):
    m = np.array(mouse, dtype=np.float32)
    for i, cc in enumerate(corners):
        if _dist(m, cc) <= handle_radius:
            return "corner", i
    rot_r = min(_ROT_HANDLE_RADIUS, handle_radius)
    if _dist(m, mids[0]) <= rot_r:
        return "rotate", None
    poly = corners.reshape(-1, 1, 2)
    import cv2
    if cv2.pointPolygonTest(poly, (float(m[0]), float(m[1])), False) >= 0:
        return "move", None
    return None, None

class RoiEditor(QObject):
    geometry_dragged = Signal(str, dict)
    roi_clicked      = Signal(str)

    def __init__(self, main_img, preview: PreviewView, parent=None):
        super().__init__(parent)
        self._img = main_img
        self._preview = preview
        self._ctrl = None
        self._drag = None
        self._zoom = 1.0
        self._zoom_min = 1.0
        self._zoom_max = 10.0
        self._zoom_step = 1.1
        self._pan = (0.0, 0.0)
        main_img.installEventFilter(self)

    def set_controller(self, ctrl):
        self._ctrl = ctrl

    def _to_image(self, pos):
        iw, ih = self._preview.widget_to_image(pos)
        z = self._zoom
        return (iw - self._pan[0]) / z, (ih - self._pan[1]) / z

    def eventFilter(self, obj, ev):
        if obj is not self._img or self._ctrl is None:
            return False
        et = ev.type()
        if et == QEvent.Type.MouseButtonPress and ev.button() == Qt.MouseButton.LeftButton:
            return self._on_press(ev)
        if et == QEvent.Type.MouseMove and (ev.buttons() & Qt.MouseButton.LeftButton):
            return self._on_move(ev)
        if et == QEvent.Type.MouseButtonRelease and ev.button() == Qt.MouseButton.LeftButton:
            return self._on_release(ev)
        if et == QEvent.Type.Wheel:
            return self._on_wheel(ev)
        return False

    def _on_press(self, ev):
        ctx = self._ctrl._app_ctx.ref_context
        if ctx is None or ctx.center is None:
            return False
        wx, wy = self._to_image(ev.position().toPoint())
        # 1) hit-test по выбранному ROI
        sel = self._ctrl.selected
        if sel is not None:
            corners, _, _ = sel.corners_at(ctx.center, delta_angle=0.0)
            corners = np.asarray(corners, np.float32)
            mids = side_midpoints(corners)
            hr = _effective_handle_radius(sel.width, sel.height)
            kind, idx = _hit_test((wx, wy), corners, mids, hr)
            if kind is not None:
                self._snapshot_drag(sel, kind, idx, wx, wy)
                return True
        # 2) клик по любому ROI — select + начать move
        for name, roi in self._ctrl.rois.items():
            corners, _, _ = roi.corners_at(ctx.center, delta_angle=0.0)
            corners = np.asarray(corners, np.float32)
            import cv2
            if cv2.pointPolygonTest(corners.reshape(-1, 1, 2),
                                    (float(wx), float(wy)), False) >= 0:
                self._ctrl.select(name)
                self.roi_clicked.emit(name)
                self._snapshot_drag(roi, "move", None, wx, wy)
                return True
        return False

    def _snapshot_drag(self, roi, kind, idx, wx, wy):
        self._drag = {
            "name": roi.name, "kind": kind, "idx": idx,
            "start": (wx, wy),
            "center": roi.roi_center_at(self._ctrl._app_ctx.ref_context.center, 0.0),
            "size": (roi.width, roi.height),
            "angle": float(np.radians(roi.rotation_angle)),
            "sign": None,
        }
        if kind == "corner":
            signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            self._drag["sign"] = signs[idx]

    def _on_move(self, ev):
        if self._drag is None:
            return False
        ctx = self._ctrl._app_ctx.ref_context
        if ctx is None:
            return False
        wx, wy = self._to_image(ev.position().toPoint())
        d = self._drag
        dx = wx - d["start"][0]
        dy = wy - d["start"][1]
        dcx, dcy = d["center"]
        da = d["angle"]
        R = rot_matrix(da)
        offset = None; width = None; height = None; angle_deg = None

        if d["kind"] == "move":
            cx, cy = dcx + dx, dcy + dy
            ref_cx, ref_cy = ctx.center
            offset = (cx - ref_cx, cy - ref_cy)
        elif d["kind"] == "rotate":
            new_angle = float(np.arctan2(wy - dcy, wx - dcx)) + np.pi / 2.0
            cx, cy = dcx, dcy
            ref_cx, ref_cy = ctx.center
            offset = (cx - ref_cx, cy - ref_cy)
            angle_deg = normalize_angle_deg(np.degrees(new_angle))
        else:  # corner
            sx, sy = d["sign"]
            dw, dh = d["size"]
            opp_local = np.array([-sx * dw / 2.0, -sy * dh / 2.0], np.float32)
            opp_world = np.array([dcx, dcy], np.float32) + R @ opp_local
            target = np.array([wx, wy], np.float32)
            new_center = (opp_world + target) / 2.0
            diag_local = R.T @ (target - opp_world)
            cx, cy = float(new_center[0]), float(new_center[1])
            ref_cx, ref_cy = ctx.center
            offset = (cx - ref_cx, cy - ref_cy)
            width = max(abs(float(diag_local[0])), _MIN_SIZE)
            height = max(abs(float(diag_local[1])), _MIN_SIZE)

        kw = {}
        if offset is not None: kw["offset"] = offset
        if width is not None: kw["width"] = width
        if height is not None: kw["height"] = height
        if angle_deg is not None: kw["rotation_angle"] = angle_deg
        self.geometry_dragged.emit(d["name"], kw)
        return True

    def _on_release(self, ev):
        self._drag = None
        return False

    def _on_wheel(self, ev):
        delta = ev.angleDelta().y()
        if delta == 0:
            return False
        factor = self._zoom_step if delta > 0 else 1.0 / self._zoom_step
        old_z = self._zoom
        new_z = max(self._zoom_min, min(self._zoom_max, old_z * factor))
        if new_z == old_z and self._pan == (0.0, 0.0):
            return False
        pos = ev.position().toPoint()
        iw, ih = self._preview.widget_to_image(pos)
        # world point under cursor (with old zoom/pan)
        wx = (iw - self._pan[0]) / old_z
        wy = (ih - self._pan[1]) / old_z
        self._zoom = new_z
        self._pan = (iw - wx * new_z, ih - wy * new_z)
        if new_z == 1.0:
            self._pan = (0.0, 0.0)
        # перерисовать — через rois_changed (MainWindow._on_rois_changed)
        self._ctrl.rois_changed.emit()
        return True
```

**Замечание по zoom:** перерисовка zoom/pan в `main_img` требует, чтобы `_show_canvas` применял zoom/pan к canvas. В `_base_canvas`/`render_overlay` этого нет. Для простоты на первом этапе zoom/pan можно **не применять к отображению** (оставить только на уровне eventFilter для точности hit-test), либо добавить в `_show_canvas` обёртку `cv2.warpAffine` с матрицей `[[z,0,pan_x],[0,z,pan_y]]` (как в `roi_selector._affine_for_warp`). **Рекомендую второй вариант** — иначе zoom/pan не виден. Матрица и логика — из `roi_selector._affine_for_warp`.

### 6.6. `GUI/py/ROISettingsWidget.py`

```python
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from ..ROI_settings_widget import Ui_ROI_settings_widget

class ROISettingsWidget(QWidget):
    selected               = Signal(str)
    geometry_changed       = Signal(str, dict)
    name_changed           = Signal(str, str)
    ocr_params_toggled     = Signal(str, bool)
    contour_params_toggled = Signal(str, bool)
    validation_changed     = Signal(str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui = Ui_ROI_settings_widget()
        self.ui.setupUi(self)
        self.setAutoFillBackground(True)
        self._name: str | None = None
        self._loading = False

        self.ui.ocr_params_panel.setVisible(False)
        self.ui.contour_params_panel.setVisible(False)
        self.ui.select_OCR_params_btn.setCheckable(True)
        self.ui.select_contour_params_btn.setCheckable(True)

        for w in (self.ui.ROI_offset_x_edit, self.ui.ROI_offset_y_edit,
                  self.ui.ROI_width_edit, self.ui.ROI_heigth_edit,
                  self.ui.ROI_angle_edit):
            w.editingFinished.connect(self._on_geometry_edited)
        self.ui.roi_name_edit.editingFinished.connect(self._on_name_edited)
        self.ui.select_OCR_params_btn.toggled.connect(self._on_ocr_toggled)
        self.ui.select_contour_params_btn.toggled.connect(self._on_contour_toggled)
        self.ui.ROI_validation_string_edit.editingFinished.connect(self._on_validation_edited)
        self.ui.ROI_OCR_bin_thereshold_edit.editingFinished.connect(self._on_validation_edited)
        self.ui.ROI_contours_bin_thereshold_edit.editingFinished.connect(self._on_validation_edited)

    def mousePressEvent(self, e):
        if self._name is not None:
            self.selected.emit(self._name)
        super().mousePressEvent(e)

    def set_selected(self, on: bool):
        self.setStyleSheet(
            "ROISettingsWidget { background-color: #1565C0; }" if on else ""
        )

    def set_roi(self, roi):
        self._loading = True
        self._name = roi.name
        self.ui.roi_name_edit.setText(roi.name)
        self.ui.ROI_offset_x_edit.setText(f"{roi.offset[0]:.1f}")
        self.ui.ROI_offset_y_edit.setText(f"{roi.offset[1]:.1f}")
        self.ui.ROI_width_edit.setText(f"{roi.width:.1f}")
        self.ui.ROI_heigth_edit.setText(f"{roi.height:.1f}")
        self.ui.ROI_angle_edit.setText(f"{roi.rotation_angle:.1f}")
        self.ui.ROI_validation_string_edit.setText(roi.OCR_allowlist or "")
        self.ui.ROI_OCR_bin_thereshold_edit.setText(
            "" if roi.ocr_bin_threshold is None else str(roi.ocr_bin_threshold))
        self.ui.ROI_contours_bin_thereshold_edit.setText(
            "" if roi.cont_bin_threshold is None else str(roi.cont_bin_threshold))
        self._loading = False

    def apply_geometry(self, *, offset=None, width=None, height=None, rotation_angle=None):
        self._loading = True
        if offset is not None:
            self.ui.ROI_offset_x_edit.setText(f"{offset[0]:.1f}")
            self.ui.ROI_offset_y_edit.setText(f"{offset[1]:.1f}")
        if width is not None:
            self.ui.ROI_width_edit.setText(f"{width:.1f}")
        if height is not None:
            self.ui.ROI_heigth_edit.setText(f"{height:.1f}")
        if rotation_angle is not None:
            self.ui.ROI_angle_edit.setText(f"{rotation_angle:.1f}")
        self._loading = False

    def _on_geometry_edited(self):
        if self._loading or self._name is None:
            return
        try:
            ox = float(self.ui.ROI_offset_x_edit.text())
            oy = float(self.ui.ROI_offset_y_edit.text())
            w = float(self.ui.ROI_width_edit.text())
            h = float(self.ui.ROI_heigth_edit.text())
            a = float(self.ui.ROI_angle_edit.text())
        except ValueError:
            return
        self.geometry_changed.emit(self._name, {
            "offset": (ox, oy), "width": w, "height": h, "rotation_angle": a,
        })

    def _on_name_edited(self):
        if self._loading or self._name is None:
            return
        new = self.ui.roi_name_edit.text().strip()
        if not new or new == self._name:
            return
        self.name_changed.emit(self._name, new)

    def _on_ocr_toggled(self, on: bool):
        self.ui.ocr_params_panel.setVisible(on)
        if self._name is not None:
            self.ocr_params_toggled.emit(self._name, on)

    def _on_contour_toggled(self, on: bool):
        self.ui.contour_params_panel.setVisible(on)
        if self._name is not None:
            self.contour_params_toggled.emit(self._name, on)

    def _on_validation_edited(self):
        if self._loading or self._name is None:
            return
        d = {"allowlist": self.ui.ROI_validation_string_edit.text()}
        d["ocr_bt"] = _parse_int_or_ellipsis(self.ui.ROI_OCR_bin_thereshold_edit.text())
        d["cont_bt"] = _parse_int_or_ellipsis(self.ui.ROI_contours_bin_thereshold_edit.text())
        self.validation_changed.emit(self._name, d)

def _parse_int_or_ellipsis(txt):
    txt = (txt or "").strip()
    if not txt:
        return ...
    try:
        return int(txt)
    except ValueError:
        return ...
```

### 6.7. `GUI/py/MainWindow.py` (патч — фрагменты)

```python
# imports
import os
from PySide6.QtWidgets import QFileDialog
from PySide6.QtCore import QEvent

from backend import img_process as ip
from backend import constants as c
from backend.ocr import getTextFromImg
from controllers.roi_controller import ROIController
from frontend.widgets.roi_editor import RoiEditor

# в __init__ после RefContextController:
self._roi_ctrl = ROIController(self._log_ctrl, self._app_ctx, parent=self)
self._widgets: dict[str, ROISettingsWidget] = {}
self._roi_editor = RoiEditor(self.ui.main_img, self._preview, parent=self)
self._roi_editor.set_controller(self._roi_ctrl)
self._active_preview = None
self._active_preview_name = None

self._roi_ctrl.roi_added.connect(self._on_roi_added)
self._roi_ctrl.roi_removed.connect(self._on_roi_removed)
self._roi_ctrl.roi_renamed.connect(self._on_roi_renamed)
self._roi_ctrl.rois_changed.connect(self._on_rois_changed)
self._roi_ctrl.selection_changed.connect(self._on_selection_changed)
self._roi_ctrl.loaded.connect(self._on_rois_loaded)
self._roi_ctrl.saved.connect(self._on_rois_saved)

self._roi_editor.geometry_dragged.connect(self._on_geometry_dragged)
self._roi_editor.roi_clicked.connect(self._roi_ctrl.select)

# переподключить камеру и ref_ctrl
self._camera.frame_ready.disconnect(self._preview.set_frame)
self._camera.frame_ready.connect(self._on_camera_frame)
self._ref_ctrl.preview_ready.disconnect(self._preview.set_frame)
self._ref_ctrl.preview_ready.connect(self._show_canvas)

# кнопки
self.ui.addROI_btn.clicked.connect(self._on_add_roi)
self.ui.copyROI_btn.clicked.connect(self._on_copy_roi)
self.ui.delROI_btn.clicked.connect(self._on_delete_roi)
self.ui.saveROI_btn.clicked.connect(self._on_save_roi)
self.ui.loadROIs_btn.clicked.connect(self._on_load_rois)
self.ui.cancelROI_btn.clicked.connect(lambda: self._roi_ctrl.select(None))

# eventFilter на resize main_img
self.ui.main_img.installEventFilter(self)

def eventFilter(self, obj, ev):
    if obj is self.ui.main_img and ev.type() == QEvent.Type.Resize:
        self._preview._render()
    return super().eventFilter(obj, ev)

def _on_camera_frame(self, frame):
    if self._app_ctx.ref_context is not None:
        return
    self._preview.set_frame(frame)

def _base_canvas(self):
    ctx = self._app_ctx.ref_context
    if ctx is None:
        return None
    return ip.render_img(image=ctx.bgr_img, contours=[ctx.ext_contour], center=True)

def _show_canvas(self, canvas):
    if canvas is None:
        return
    # TODO zoom/pan: применить матрицу [[z,0,pan_x],[0,z,pan_y]] если нужно
    if self._roi_ctrl.rois:
        canvas = self._roi_ctrl.render_overlay(canvas)
    self._preview.set_frame(canvas)

def _on_add_roi(self):
    if not self._require_ref_context():
        return
    self._roi_ctrl.add_roi()

def _on_copy_roi(self):
    if not self._require_ref_context():
        return
    sel = self._roi_ctrl.selected
    if sel is None:
        self._log.err("copy ROI: select a ROI first")
        return
    self._roi_ctrl.copy_roi(sel.name)

def _on_delete_roi(self):
    if not self._require_ref_context():
        return
    sel = self._roi_ctrl.selected
    if sel is None:
        self._log.err("delete ROI: select a ROI first")
        return
    self._roi_ctrl.remove_roi(sel.name)

def _on_save_roi(self):
    if not self._require_ref_context():
        return
    json_name = (self.ui.ROIs_filename_edit.text() or "").strip() or c.MULTIROI_JSON_NAME
    self._roi_ctrl.save(json_name)

def _on_load_rois(self):
    path, _ = QFileDialog.getOpenFileName(
        self, "Load MultiROI", c.REF_ROIS_DIR,
        "MultiROI JSON (*.json);;All files (*)",
    )
    if not path:
        return
    self._roi_ctrl.load(path)

def _on_roi_added(self, roi):
    w = ROISettingsWidget(self.ui.scrollAreaWidgetContents_2)
    w.set_roi(roi)
    w.selected.connect(self._roi_ctrl.select)
    w.geometry_changed.connect(self._on_widget_geometry_changed)
    w.name_changed.connect(self._on_widget_name_changed)
    w.ocr_params_toggled.connect(self._on_ocr_toggled)
    w.contour_params_toggled.connect(self._on_contour_toggled)
    w.validation_changed.connect(self._on_validation_changed)
    layout = self.ui.verticalLayout_8
    idx = layout.indexOf(self.ui.verticalSpacer)
    layout.insertWidget(idx, w)
    self._widgets[roi.name] = w
    self._log.mes(f"ROI widget added: {roi.name}")

def _on_roi_removed(self, name):
    w = self._widgets.pop(name, None)
    if w:
        w.setParent(None)
        w.deleteLater()

def _on_roi_renamed(self, old, new):
    w = self._widgets.pop(old, None)
    if w:
        w.set_roi(self._roi_ctrl.rois[new])
        self._widgets[new] = w

def _on_rois_loaded(self, path):
    for w in self._widgets.values():
        w.setParent(None); w.deleteLater()
    self._widgets.clear()
    for roi in self._roi_ctrl.rois.values():
        self._on_roi_added(roi)
    self.ui.ROIs_filename_edit.setText(os.path.basename(path))
    self._show_canvas(self._base_canvas())

def _on_rois_saved(self, path):
    self._log.mes(f"ROIs saved -> {path}")

def _on_selection_changed(self, roi):
    for name, w in self._widgets.items():
        w.set_selected(roi is not None and name == roi.name)
    self._show_canvas(self._base_canvas())

def _on_rois_changed(self):
    self._show_canvas(self._base_canvas())

def _on_geometry_dragged(self, name, kw):
    self._roi_ctrl.update_geometry(name, **kw)
    w = self._widgets.get(name)
    if w:
        w.apply_geometry(**kw)

def _on_widget_geometry_changed(self, name, kw):
    self._roi_ctrl.update_geometry(name, **kw)

def _on_widget_name_changed(self, old, new):
    if not self._roi_ctrl.rename(old, new):
        w = self._widgets.get(old)
        if w:
            w.set_roi(self._roi_ctrl.rois[old])

def _on_validation_changed(self, name, d):
    kw = {}
    if "allowlist" in d: kw["ocr_allowlist"] = d["allowlist"]
    if "ocr_bt" in d: kw["ocr_bin_threshold"] = d["ocr_bt"]
    if "cont_bt" in d: kw["cont_bin_threshold"] = d["cont_bt"]
    self._roi_ctrl.update_validation(name, **kw)

def _on_ocr_toggled(self, name, on):
    if on:
        if self._active_preview == "contour":
            w = self._widgets.get(self._active_preview_name)
            if w: w.ui.select_contour_params_btn.setChecked(False)
        self._active_preview = "ocr"
        self._active_preview_name = name
        self._show_ocr_preview(name)
    elif self._active_preview == "ocr" and self._active_preview_name == name:
        self._active_preview = None
        self._active_preview_name = None
        self._show_canvas(self._base_canvas())

def _show_ocr_preview(self, name):
    roi = self._roi_ctrl.rois.get(name)
    ctx = self._app_ctx.ref_context
    if roi is None or ctx is None:
        return
    patch = roi.extract(ctx.bgr_img, ctx.center, delta_angle=0.0)
    if patch is None or patch.size == 0:
        self._log.err(f"OCR preview: cannot extract '{name}'")
        return
    thr = roi.ocr_bin_threshold if roi.ocr_bin_threshold is not None else ctx.ref_low_threshold
    allow = roi.OCR_allowlist or ""
    try:
        text, prep = getTextFromImg(patch, ocr_bin_threshold=thr, allowlist=allow, debug=True)
    except Exception as e:
        text = f"<OCR error: {e}>"
        prep = ip.OCR_imgPreprocess(patch, thr)
    # _render_ocr_preview — перенести из backend/operation/settings.py
    vis = _render_ocr_preview(prep, text)
    self._preview.set_frame(vis)

def _on_contour_toggled(self, name, on):
    # аналогично _on_ocr_toggled, _show_contour_preview
    ...

def _show_contour_preview(self, name):
    # аналогично setROIcontours: ip.extract_contours_from_bgr, ip.pick_main_contour,
    # ip._render_roi_contours, _resize_for_preview
    ...
```

**`_render_ocr_preview`, `_resize_for_preview`** — перенести из `backend/operation/settings.py` в `backend/img_process.py` (public), чтобы `MainWindow` мог их импортировать без `backend.operation` (избегаем циклических зависимостей frontend→operation). В `settings.py` оставить тонкие обёртки.

### 6.8. `backend/img_process.py` (перенос хелперов)

Добавить в конец модуля:

```python
_PREVIEW_MAX_WIDTH = 1000
_PREVIEW_MAX_HIGHT = 540  # c.CAM_HEIGHT/2

def resize_for_preview(img): ...
def render_ocr_preview(prep_img, text): ...
def render_roi_contours(patch, contours, main_cnt, name, thr, min_len, scale=5): ...
```

(код — из `settings.py`, `_resize_for_preview`/`_render_ocr_preview`/`_render_roi_contours`).

---

## 7. Порядок реализации

1. **`AppContext`** (§6.1) + **`RefContextController`** (§6.2). Маленький, безопасный.
2. **`ROIController`** (§6.3). Без UI — проверяется логами.
3. **Правка `.ui`** (§5) + перекомпиляция.
4. **`ROISettingsWidget`** (§6.6).
5. **`PreviewView`** (§6.4).
6. **`RoiEditor`** (§6.5).
7. **`MainWindow`** (§6.7) + перенос хелперов в `img_process` (§6.8).
8. **Превью параметров** (`_on_ocr_toggled`/`_on_contour_toggled`, `_show_ocr_preview`/`_show_contour_preview`).

---

## 8. Риски и замечания

- **`json_process.read_MultiROI`** не возвращает путь к контексту. В `ROIController.load` резолвим вручную через `js._read_json(path)` (приватная, но стабильная). Альтернатива — добавить `read_MultiROI_with_path` в `json_process` (не делаем, чтобы не трогать модуль).
- **`MultiROI.add`** кидает `KeyError` на дубль. При `copy`/`rename` уникальность гарантируется в `_rois`; при `load` дубли в файле → `KeyError` (лог).
- **`delta_angle`** везде `0.0` (этап валидации не трогаем).
- **`ROI_heigth_edit`** — опечатка в `.ui` (`heigth`). Оставляем, в коде используем `ui.ROI_heigth_edit`.
- **`cancelROI_btn`** в UI есть (в `main_wind.py` — `self.cancelROI_btn`), подключаем.
- **`select_OCR_params_btn`/`select_contour_params_btn`** — в `.ui` уже есть, ставим `checkable=true` (правка §5).
- **OCR-превью** синхронно (может подвесить UI на время Tesseract; как в исходнике).
- **Zoom/pan в `RoiEditor`** — eventFilter учитывает zoom/pan для hit-test, но отображение (`_show_canvas`) по умолчанию zoom/pan не применяет. Нужно либо добавить `cv2.warpAffine` в `_show_canvas` (рекомендуется), либо на первом этапе zoom/pan не отображать (только для точности кликов). Матрица — из `roi_selector._affine_for_warp`.
- **`_on_camera_frame`** — при активном `RefContext` live-кадры не показываем (в LOADED/TUNING камера на паузе, но хвостовые кадры отбрасываются `_paused_out` в `CameraController` — двойная защита).
- **`eventFilter` на `main_img`** — несколько фильтров (MainWindow для Resize, RoiEditor для мыши) допустимы; оба возвращают `False` для не своих событий, конфликта нет.

---

## 9. Тестовый сценарий (smoke)

1. Запустить приложение. Камера live, `main_img` показывает кадры.
2. `select_RefContext_params_btn` → TUNING. Крутить `bin_threshold`/`min_contour_len`.
3. `saveRefContext_btn` → контекст сохранён, `AppContext.ref_context` установлен, `ref_context_path` заполнен. `main_img` показывает `bgr_img + contour`.
4. Переключиться на вкладку ROIs. `addROI_btn` → создан `roi_0`, виджет появился, ROI нарисован голубым (выбран).
5. Drag ROI в `main_img` → LineEdit обновляются на каждый move.
6. Поменять `width` в LineEdit → Enter → ROI перестроился.
7. `copyROI_btn` → `roi_0_1`. `delROI_btn` (для выбранного) → удалён.
8. `cancelROI_btn` → selection=None, все ROI синие, виджеты без подсветки.
9. `saveROI_btn` (при сохранённом контексте) → `REF_ROIS_DIR/MultiROI_context.json` создан.
10. Перезапуск. `loadRefContext_btn` → контекст. `loadROIs_btn` → MultiROI + контекст, виджеты пересозданы.
11. `select_OCR_params_btn` → панель, превью в `main_img`. Повторное нажатие → назад. `select_contour_params_btn` — аналогично (взаимоисключающе).
12. `cancelRefContext_btn` (в LOADED) → контекст сброшен, ROI очищены, live-камера.

---

## 10. Если начинаете новый чат

Скопируйте этот документ целиком. Он самодостаточен: содержит структуру проекта, релевантные фрагменты существующего кода, все принятые решения (вопросы/ответы), полный код новых/изменённых файлов и порядок реализации. Ничего из предыдущей переписки не требуется.

Для продолжения работы уточните, с какого шага §7 начинать — и запросите файл(ы) целиком, если нужно.
