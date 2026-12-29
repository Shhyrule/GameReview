from .sub_widget.game_info_widget import GameInfoWidget
from .sub_widget.game_library_widget import GameLibraryWidget
from .sub_widget.game_genre_widget import GameGenreWidget
from .sub_widget.game_tag_widget import GameTagWidget
from .sub_widget.dimension_widget import DimensionWidget

WIDGET_LIST = [
    ["游戏库", GameLibraryWidget],
    ["创建新游戏", GameInfoWidget], 
    ["编辑游戏类型", GameGenreWidget],
    ["编辑游戏标签", GameTagWidget],
    ["编辑评价维度", DimensionWidget],
]