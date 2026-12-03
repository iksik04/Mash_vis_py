from unittest.mock import MagicMock, patch
import numpy as np
import pytest

from backend import constants as c
from backend.operation.process import grab_frame


@patch("backend.operation.process.cv2.VideoCapture")
def test_grab_frame_success(mock_video_capture):
    """Проверка успешного получения кадра и настройки параметров камеры."""
    # Создаем имитацию объекта камеры и фейковый кадр (черное изображение)
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True
    fake_frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    mock_cap.read.return_value = (True, fake_frame)
    mock_video_capture.return_value = mock_cap

    # Вызываем функцию с кастомным индексом камеры
    result = grab_frame(cam_index=1)

    # Проверяем, что камера инициализирована с нужным индексом
    mock_video_capture.assert_called_once_with(1)
    # Проверяем установку разрешения
    mock_cap.set.assert_any_call(3, c.CAM_WIDTH)   # cv2.CAP_PROP_FRAME_WIDTH == 3
    mock_cap.set.assert_any_call(4, c.CAM_HEIGHT)  # cv2.CAP_PROP_FRAME_HEIGHT == 4
    # Проверяем освобождение ресурса и возврат кадра
    mock_cap.release.assert_called_once()
    assert np.array_equal(result, fake_frame)


@patch("backend.operation.process.cv2.VideoCapture")
def test_grab_frame_camera_not_opened(mock_video_capture):
    """Проверка выброса IOError, если камера не открылась."""
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = False
    mock_video_capture.return_value = mock_cap

    with pytest.raises(IOError, match="grab_frame can not get frame"):
        grab_frame()

    # Проверяем, что использовался индекс по умолчанию
    mock_video_capture.assert_called_once_with(c.CAM_INDEX)
    mock_cap.read.assert_not_called()


@pytest.mark.parametrize(
    "read_return",
    [
        (False, None),
        (False, np.zeros((10, 10, 3))),
        (True, None),
    ],
)
@patch("backend.operation.process.cv2.VideoCapture")
def test_grab_frame_read_failure(mock_video_capture, read_return):
    """Проверка выброса IOError и освобождения камеры при сбое чтения кадра."""
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True
    mock_cap.read.return_value = read_return
    mock_video_capture.return_value = mock_cap

    with pytest.raises(IOError, match="grab_frame can not get frame"):
        grab_frame()

    # Важно: камера должна быть освобождена даже при неудачном чтении
    mock_cap.release.assert_called_once()