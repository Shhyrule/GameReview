from .sub_widget.game_info_widget import GameInfoWidget
from .sub_widget.game_library_widget import GameLibraryWidget
from .sub_widget.game_genre_widget import GameGenreWidget

WIDGET_LIST = [
    ["游戏库", GameLibraryWidget],
    ["创建新游戏", GameInfoWidget], 
    ["编辑游戏类型", GameGenreWidget],
]