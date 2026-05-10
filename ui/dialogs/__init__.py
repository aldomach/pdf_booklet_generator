"""
Módulo dialogs
"""
from .image_position_dialog import ImagePositionDialog
from .insertion_dialog import BlankInsertionDialog
from .modules_dialog import ModulesDialog
from .numbering_dialog import PageNumberingDialog
from .pages_exclusion_dialog import PagesExclusionDialog
from .booklet_help_dialog import BookletHelpDialog

__all__ = [
    'ImagePositionDialog',
    'BlankInsertionDialog',
    'ModulesDialog',
    'PageNumberingDialog',
    'PagesExclusionDialog',
    'BookletHelpDialog',
]
