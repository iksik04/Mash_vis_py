# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'ui_ROI_settings_widget.ui'
##
## Created by: Qt User Interface Compiler version 6.12.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QSlider, QSpacerItem,
    QVBoxLayout, QWidget)

class Ui_ROI_settings_widget(object):
    def setupUi(self, ROI_settings_widget):
        if not ROI_settings_widget.objectName():
            ROI_settings_widget.setObjectName(u"ROI_settings_widget")
        ROI_settings_widget.resize(489, 494)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(ROI_settings_widget.sizePolicy().hasHeightForWidth())
        ROI_settings_widget.setSizePolicy(sizePolicy)
        self.verticalLayout = QVBoxLayout(ROI_settings_widget)
        self.verticalLayout.setSpacing(0)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.widget = QWidget(ROI_settings_widget)
        self.widget.setObjectName(u"widget")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.widget.sizePolicy().hasHeightForWidth())
        self.widget.setSizePolicy(sizePolicy1)
        self.widget.setMinimumSize(QSize(0, 50))
        self.widget.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_5 = QHBoxLayout(self.widget)
        self.horizontalLayout_5.setObjectName(u"horizontalLayout_5")
        self.label_2 = QLabel(self.widget)
        self.label_2.setObjectName(u"label_2")

        self.horizontalLayout_5.addWidget(self.label_2)

        self.roi_name_edit = QLineEdit(self.widget)
        self.roi_name_edit.setObjectName(u"roi_name_edit")

        self.horizontalLayout_5.addWidget(self.roi_name_edit)


        self.verticalLayout.addWidget(self.widget)

        self.horizontalLayout = QHBoxLayout()
        self.horizontalLayout.setSpacing(0)
        self.horizontalLayout.setObjectName(u"horizontalLayout")
        self.verticalLayout_2 = QVBoxLayout()
        self.verticalLayout_2.setSpacing(0)
        self.verticalLayout_2.setObjectName(u"verticalLayout_2")
        self.widget_2 = QWidget(ROI_settings_widget)
        self.widget_2.setObjectName(u"widget_2")
        sizePolicy1.setHeightForWidth(self.widget_2.sizePolicy().hasHeightForWidth())
        self.widget_2.setSizePolicy(sizePolicy1)
        self.widget_2.setMinimumSize(QSize(0, 50))
        self.widget_2.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_6 = QHBoxLayout(self.widget_2)
        self.horizontalLayout_6.setObjectName(u"horizontalLayout_6")
        self.label_3 = QLabel(self.widget_2)
        self.label_3.setObjectName(u"label_3")

        self.horizontalLayout_6.addWidget(self.label_3)

        self.ROI_offset_x_edit = QLineEdit(self.widget_2)
        self.ROI_offset_x_edit.setObjectName(u"ROI_offset_x_edit")
        self.ROI_offset_x_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_6.addWidget(self.ROI_offset_x_edit)

        self.horizontalSpacer_2 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_6.addItem(self.horizontalSpacer_2)


        self.verticalLayout_2.addWidget(self.widget_2)

        self.widget_4 = QWidget(ROI_settings_widget)
        self.widget_4.setObjectName(u"widget_4")
        sizePolicy1.setHeightForWidth(self.widget_4.sizePolicy().hasHeightForWidth())
        self.widget_4.setSizePolicy(sizePolicy1)
        self.widget_4.setMinimumSize(QSize(0, 50))
        self.widget_4.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_8 = QHBoxLayout(self.widget_4)
        self.horizontalLayout_8.setObjectName(u"horizontalLayout_8")
        self.label = QLabel(self.widget_4)
        self.label.setObjectName(u"label")

        self.horizontalLayout_8.addWidget(self.label)

        self.ROI_width_edit = QLineEdit(self.widget_4)
        self.ROI_width_edit.setObjectName(u"ROI_width_edit")
        self.ROI_width_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_8.addWidget(self.ROI_width_edit)

        self.horizontalSpacer_5 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_8.addItem(self.horizontalSpacer_5)


        self.verticalLayout_2.addWidget(self.widget_4)


        self.horizontalLayout.addLayout(self.verticalLayout_2)

        self.verticalLayout_4 = QVBoxLayout()
        self.verticalLayout_4.setObjectName(u"verticalLayout_4")
        self.widget_3 = QWidget(ROI_settings_widget)
        self.widget_3.setObjectName(u"widget_3")
        sizePolicy1.setHeightForWidth(self.widget_3.sizePolicy().hasHeightForWidth())
        self.widget_3.setSizePolicy(sizePolicy1)
        self.widget_3.setMinimumSize(QSize(0, 50))
        self.widget_3.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_7 = QHBoxLayout(self.widget_3)
        self.horizontalLayout_7.setObjectName(u"horizontalLayout_7")
        self.label_4 = QLabel(self.widget_3)
        self.label_4.setObjectName(u"label_4")

        self.horizontalLayout_7.addWidget(self.label_4)

        self.ROI_offset_y_edit = QLineEdit(self.widget_3)
        self.ROI_offset_y_edit.setObjectName(u"ROI_offset_y_edit")
        self.ROI_offset_y_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_7.addWidget(self.ROI_offset_y_edit)

        self.horizontalSpacer_3 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_7.addItem(self.horizontalSpacer_3)


        self.verticalLayout_4.addWidget(self.widget_3)

        self.widget_5 = QWidget(ROI_settings_widget)
        self.widget_5.setObjectName(u"widget_5")
        sizePolicy1.setHeightForWidth(self.widget_5.sizePolicy().hasHeightForWidth())
        self.widget_5.setSizePolicy(sizePolicy1)
        self.widget_5.setMinimumSize(QSize(0, 50))
        self.widget_5.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_9 = QHBoxLayout(self.widget_5)
        self.horizontalLayout_9.setObjectName(u"horizontalLayout_9")
        self.label_6 = QLabel(self.widget_5)
        self.label_6.setObjectName(u"label_6")

        self.horizontalLayout_9.addWidget(self.label_6)

        self.ROI_heigth_edit = QLineEdit(self.widget_5)
        self.ROI_heigth_edit.setObjectName(u"ROI_heigth_edit")
        self.ROI_heigth_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_9.addWidget(self.ROI_heigth_edit)

        self.horizontalSpacer_4 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_9.addItem(self.horizontalSpacer_4)


        self.verticalLayout_4.addWidget(self.widget_5)


        self.horizontalLayout.addLayout(self.verticalLayout_4)


        self.verticalLayout.addLayout(self.horizontalLayout)

        self.widget_6 = QWidget(ROI_settings_widget)
        self.widget_6.setObjectName(u"widget_6")
        sizePolicy1.setHeightForWidth(self.widget_6.sizePolicy().hasHeightForWidth())
        self.widget_6.setSizePolicy(sizePolicy1)
        self.widget_6.setMinimumSize(QSize(0, 50))
        self.widget_6.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_10 = QHBoxLayout(self.widget_6)
        self.horizontalLayout_10.setObjectName(u"horizontalLayout_10")
        self.label_7 = QLabel(self.widget_6)
        self.label_7.setObjectName(u"label_7")

        self.horizontalLayout_10.addWidget(self.label_7)

        self.ROI_angle_edit = QLineEdit(self.widget_6)
        self.ROI_angle_edit.setObjectName(u"ROI_angle_edit")
        self.ROI_angle_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_10.addWidget(self.ROI_angle_edit)

        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_10.addItem(self.horizontalSpacer)


        self.verticalLayout.addWidget(self.widget_6)

        self.widget_7 = QWidget(ROI_settings_widget)
        self.widget_7.setObjectName(u"widget_7")
        sizePolicy1.setHeightForWidth(self.widget_7.sizePolicy().hasHeightForWidth())
        self.widget_7.setSizePolicy(sizePolicy1)
        self.widget_7.setMinimumSize(QSize(0, 50))
        self.widget_7.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_11 = QHBoxLayout(self.widget_7)
        self.horizontalLayout_11.setObjectName(u"horizontalLayout_11")
        self.select_OCR_params_btn = QPushButton(self.widget_7)
        self.select_OCR_params_btn.setObjectName(u"select_OCR_params_btn")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sizePolicy2.setHorizontalStretch(0)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.select_OCR_params_btn.sizePolicy().hasHeightForWidth())
        self.select_OCR_params_btn.setSizePolicy(sizePolicy2)
        self.select_OCR_params_btn.setMaximumSize(QSize(30, 30))
        icon = QIcon(QIcon.fromTheme(QIcon.ThemeIcon.MailMessageNew))
        self.select_OCR_params_btn.setIcon(icon)
        self.select_OCR_params_btn.setCheckable(True)

        self.horizontalLayout_11.addWidget(self.select_OCR_params_btn)

        self.label_8 = QLabel(self.widget_7)
        self.label_8.setObjectName(u"label_8")

        self.horizontalLayout_11.addWidget(self.label_8)

        self.horizontalSpacer_6 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_11.addItem(self.horizontalSpacer_6)


        self.verticalLayout.addWidget(self.widget_7)

        self.ocr_params_panel = QWidget(ROI_settings_widget)
        self.ocr_params_panel.setObjectName(u"ocr_params_panel")
        sizePolicy1.setHeightForWidth(self.ocr_params_panel.sizePolicy().hasHeightForWidth())
        self.ocr_params_panel.setSizePolicy(sizePolicy1)
        self.ocr_params_panel.setMinimumSize(QSize(0, 100))
        self.ocr_params_panel.setMaximumSize(QSize(16777215, 100))
        self.verticalLayout_5 = QVBoxLayout(self.ocr_params_panel)
        self.verticalLayout_5.setSpacing(6)
        self.verticalLayout_5.setObjectName(u"verticalLayout_5")
        self.verticalLayout_5.setContentsMargins(9, 9, 9, 9)
        self.horizontalLayout_4 = QHBoxLayout()
        self.horizontalLayout_4.setObjectName(u"horizontalLayout_4")
        self.label_5 = QLabel(self.ocr_params_panel)
        self.label_5.setObjectName(u"label_5")

        self.horizontalLayout_4.addWidget(self.label_5)

        self.ROI_validation_string_edit = QLineEdit(self.ocr_params_panel)
        self.ROI_validation_string_edit.setObjectName(u"ROI_validation_string_edit")
        self.ROI_validation_string_edit.setMaximumSize(QSize(167777, 16777215))

        self.horizontalLayout_4.addWidget(self.ROI_validation_string_edit)


        self.verticalLayout_5.addLayout(self.horizontalLayout_4)

        self.horizontalLayout_13 = QHBoxLayout()
        self.horizontalLayout_13.setSpacing(0)
        self.horizontalLayout_13.setObjectName(u"horizontalLayout_13")
        self.widget_8 = QWidget(self.ocr_params_panel)
        self.widget_8.setObjectName(u"widget_8")
        sizePolicy1.setHeightForWidth(self.widget_8.sizePolicy().hasHeightForWidth())
        self.widget_8.setSizePolicy(sizePolicy1)
        self.widget_8.setMinimumSize(QSize(0, 50))
        self.widget_8.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_14 = QHBoxLayout(self.widget_8)
        self.horizontalLayout_14.setObjectName(u"horizontalLayout_14")
        self.horizontalLayout_14.setContentsMargins(0, 0, 0, 0)
        self.label_10 = QLabel(self.widget_8)
        self.label_10.setObjectName(u"label_10")

        self.horizontalLayout_14.addWidget(self.label_10)

        self.ROI_OCR_bin_thereshold_edit = QLineEdit(self.widget_8)
        self.ROI_OCR_bin_thereshold_edit.setObjectName(u"ROI_OCR_bin_thereshold_edit")
        sizePolicy3 = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        sizePolicy3.setHorizontalStretch(0)
        sizePolicy3.setVerticalStretch(0)
        sizePolicy3.setHeightForWidth(self.ROI_OCR_bin_thereshold_edit.sizePolicy().hasHeightForWidth())
        self.ROI_OCR_bin_thereshold_edit.setSizePolicy(sizePolicy3)
        self.ROI_OCR_bin_thereshold_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_14.addWidget(self.ROI_OCR_bin_thereshold_edit)

        self.ROI_OCR_bin_thereshold_slider = QSlider(self.widget_8)
        self.ROI_OCR_bin_thereshold_slider.setObjectName(u"ROI_OCR_bin_thereshold_slider")
        sizePolicy2.setHeightForWidth(self.ROI_OCR_bin_thereshold_slider.sizePolicy().hasHeightForWidth())
        self.ROI_OCR_bin_thereshold_slider.setSizePolicy(sizePolicy2)
        self.ROI_OCR_bin_thereshold_slider.setMinimumSize(QSize(200, 0))
        self.ROI_OCR_bin_thereshold_slider.setMaximumSize(QSize(200, 16777215))
        self.ROI_OCR_bin_thereshold_slider.setMaximum(255)
        self.ROI_OCR_bin_thereshold_slider.setValue(127)
        self.ROI_OCR_bin_thereshold_slider.setTracking(True)
        self.ROI_OCR_bin_thereshold_slider.setOrientation(Qt.Orientation.Horizontal)
        self.ROI_OCR_bin_thereshold_slider.setTickPosition(QSlider.TickPosition.TicksAbove)
        self.ROI_OCR_bin_thereshold_slider.setTickInterval(10)

        self.horizontalLayout_14.addWidget(self.ROI_OCR_bin_thereshold_slider)

        self.horizontalSpacer_7 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_14.addItem(self.horizontalSpacer_7)


        self.horizontalLayout_13.addWidget(self.widget_8)


        self.verticalLayout_5.addLayout(self.horizontalLayout_13)


        self.verticalLayout.addWidget(self.ocr_params_panel)

        self.widget_9 = QWidget(ROI_settings_widget)
        self.widget_9.setObjectName(u"widget_9")
        sizePolicy1.setHeightForWidth(self.widget_9.sizePolicy().hasHeightForWidth())
        self.widget_9.setSizePolicy(sizePolicy1)
        self.widget_9.setMinimumSize(QSize(0, 50))
        self.widget_9.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_15 = QHBoxLayout(self.widget_9)
        self.horizontalLayout_15.setObjectName(u"horizontalLayout_15")
        self.select_contour_params_btn = QPushButton(self.widget_9)
        self.select_contour_params_btn.setObjectName(u"select_contour_params_btn")
        sizePolicy2.setHeightForWidth(self.select_contour_params_btn.sizePolicy().hasHeightForWidth())
        self.select_contour_params_btn.setSizePolicy(sizePolicy2)
        self.select_contour_params_btn.setMaximumSize(QSize(30, 30))
        self.select_contour_params_btn.setIcon(icon)
        self.select_contour_params_btn.setCheckable(True)

        self.horizontalLayout_15.addWidget(self.select_contour_params_btn)

        self.label_11 = QLabel(self.widget_9)
        self.label_11.setObjectName(u"label_11")

        self.horizontalLayout_15.addWidget(self.label_11)

        self.horizontalSpacer_9 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_15.addItem(self.horizontalSpacer_9)


        self.verticalLayout.addWidget(self.widget_9)

        self.contour_params_panel = QWidget(ROI_settings_widget)
        self.contour_params_panel.setObjectName(u"contour_params_panel")
        sizePolicy1.setHeightForWidth(self.contour_params_panel.sizePolicy().hasHeightForWidth())
        self.contour_params_panel.setSizePolicy(sizePolicy1)
        self.contour_params_panel.setMinimumSize(QSize(0, 50))
        self.contour_params_panel.setMaximumSize(QSize(16777215, 50))
        self.horizontalLayout_16 = QHBoxLayout(self.contour_params_panel)
        self.horizontalLayout_16.setObjectName(u"horizontalLayout_16")
        self.label_13 = QLabel(self.contour_params_panel)
        self.label_13.setObjectName(u"label_13")

        self.horizontalLayout_16.addWidget(self.label_13)

        self.ROI_contours_bin_thereshold_edit = QLineEdit(self.contour_params_panel)
        self.ROI_contours_bin_thereshold_edit.setObjectName(u"ROI_contours_bin_thereshold_edit")
        sizePolicy3.setHeightForWidth(self.ROI_contours_bin_thereshold_edit.sizePolicy().hasHeightForWidth())
        self.ROI_contours_bin_thereshold_edit.setSizePolicy(sizePolicy3)
        self.ROI_contours_bin_thereshold_edit.setMaximumSize(QSize(100, 16777215))

        self.horizontalLayout_16.addWidget(self.ROI_contours_bin_thereshold_edit)

        self.ROI_contours_bin_thereshold_slider = QSlider(self.contour_params_panel)
        self.ROI_contours_bin_thereshold_slider.setObjectName(u"ROI_contours_bin_thereshold_slider")
        sizePolicy2.setHeightForWidth(self.ROI_contours_bin_thereshold_slider.sizePolicy().hasHeightForWidth())
        self.ROI_contours_bin_thereshold_slider.setSizePolicy(sizePolicy2)
        self.ROI_contours_bin_thereshold_slider.setMinimumSize(QSize(200, 0))
        self.ROI_contours_bin_thereshold_slider.setMaximumSize(QSize(200, 16777215))
        self.ROI_contours_bin_thereshold_slider.setMaximum(255)
        self.ROI_contours_bin_thereshold_slider.setValue(127)
        self.ROI_contours_bin_thereshold_slider.setTracking(True)
        self.ROI_contours_bin_thereshold_slider.setOrientation(Qt.Orientation.Horizontal)
        self.ROI_contours_bin_thereshold_slider.setTickPosition(QSlider.TickPosition.TicksAbove)
        self.ROI_contours_bin_thereshold_slider.setTickInterval(10)

        self.horizontalLayout_16.addWidget(self.ROI_contours_bin_thereshold_slider)

        self.horizontalSpacer_10 = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_16.addItem(self.horizontalSpacer_10)


        self.verticalLayout.addWidget(self.contour_params_panel)


        self.retranslateUi(ROI_settings_widget)

        QMetaObject.connectSlotsByName(ROI_settings_widget)
    # setupUi

    def retranslateUi(self, ROI_settings_widget):
        ROI_settings_widget.setWindowTitle(QCoreApplication.translate("ROI_settings_widget", u"Form", None))
        self.label_2.setText(QCoreApplication.translate("ROI_settings_widget", u"roi_name:", None))
        self.label_3.setText(QCoreApplication.translate("ROI_settings_widget", u"offset x:", None))
        self.label.setText(QCoreApplication.translate("ROI_settings_widget", u"width:", None))
        self.label_4.setText(QCoreApplication.translate("ROI_settings_widget", u"offset y:", None))
        self.label_6.setText(QCoreApplication.translate("ROI_settings_widget", u"heigth:", None))
        self.label_7.setText(QCoreApplication.translate("ROI_settings_widget", u"angle:", None))
        self.select_OCR_params_btn.setText("")
        self.label_8.setText(QCoreApplication.translate("ROI_settings_widget", u"OCR", None))
        self.label_5.setText(QCoreApplication.translate("ROI_settings_widget", u"validation text:", None))
        self.label_10.setText(QCoreApplication.translate("ROI_settings_widget", u"bin_thereshold:", None))
        self.ROI_OCR_bin_thereshold_edit.setText(QCoreApplication.translate("ROI_settings_widget", u"127", None))
        self.select_contour_params_btn.setText("")
        self.label_11.setText(QCoreApplication.translate("ROI_settings_widget", u"Contour", None))
        self.label_13.setText(QCoreApplication.translate("ROI_settings_widget", u"bin_thereshold:", None))
        self.ROI_contours_bin_thereshold_edit.setText(QCoreApplication.translate("ROI_settings_widget", u"127", None))
    # retranslateUi

