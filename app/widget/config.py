from functools import cmp_to_key

from PyQt6.QtWidgets import (
    QPlainTextEdit,
    QFrame,
    QSpacerItem,
    QSizePolicy,
)
from PyQt6.QtGui import QFontMetrics
from PyQt6.QtCore import QCollator, QLocale

BLUE_ROUNDED_LABEL_STYLESHEET:str = """
    QLabel {
        background-color: #3498db;
        color: white;
        border-radius: 8px;
        padding: 6px 12px;
    }
"""

BLUE_ROUNDED_LINE_EDIT_STYLESHEET:str = """
    QLineEdit {
       background-color: #3498db;
        color: white;
        border-radius: 8px;
        padding: 6px 12px;
    }
    QLineEdit:focus {
       background-color: #3498db;
        color: white;
        border-radius: 8px;
        padding: 6px 12px;
    }
    QLineEdit:disabled {
        background-color: #3498db;
        color: white;
        border-radius: 8px;
        padding: 6px 12px;
    }
"""

YELLOW_ROUNDED_LABEL_STYLESHEET:str = """
    QLabel {
        background-color: #F7D774;
        color: #4A3B00;
        border-radius: 8px;
        padding: 6px 12px;
    }
"""

PURPLE_ROUNDED_LABEL_STYLESHEET:str = """
    QLabel {
        background-color: #7B5CD6;
        color: white;
        border-radius: 8px;
        padding: 6px 12px;
    }
"""

GREEN_ROUNDED_LABEL_STYLESHEET:str = """
    QLabel {
        background-color: #6FBF8E;
        color: #123D28;
        border-radius: 8px;
        padding: 6px 12px;
    }
"""

def set_plain_text_edit_max_rows(pte: QPlainTextEdit, row_num: int) -> None:
    doc = pte.document()
    fm = QFontMetrics(doc.defaultFont())
    margins = pte.contentsMargins()
    height = (
        fm.lineSpacing() * row_num
        + (doc.documentMargin() + pte.frameWidth()) * 2
        + margins.top() + margins.bottom()
    )
    pte.setFixedHeight(int(height))

def create_v_line() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.VLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    return line

def create_h_line() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Sunken)
    return line

def create_v_spacer() -> QSpacerItem:
    return QSpacerItem(10, 100, vPolicy=QSizePolicy.Policy.Expanding, hPolicy=QSizePolicy.Policy.Minimum)

def create_h_spacer() -> QSpacerItem:
    return QSpacerItem(100, 10, hPolicy=QSizePolicy.Policy.Expanding, vPolicy=QSizePolicy.Policy.Minimum)

def convert_text_to_key(text:str, language = QLocale.Language.Chinese, country = QLocale.Country.China):
    collator = QCollator(QLocale(language, country))
    return cmp_to_key(collator.compare)(text)