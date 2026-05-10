"""
Módulo viewers
"""
from .advanced_viewer import FlipPage, AdvancedViewer
from .basic_viewer import PageThumbnail, BasicViewer
from . import viewers_init

__all__ = [
    'FlipPage',
    'AdvancedViewer',
    'PageThumbnail',
    'BasicViewer',
    'viewers_init',
]
