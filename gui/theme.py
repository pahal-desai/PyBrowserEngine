"""
Theme — Dark mode color scheme and styling constants for the browser GUI.
"""


class Theme:
    """Dark theme colors and styling for the browser chrome."""

    # ── Background Colors ──
    BG_PRIMARY = '#0d1117'       # Main window background
    BG_SECONDARY = '#161b22'     # Tab bar, toolbar
    BG_TERTIARY = '#1c2128'      # Input fields, inactive tabs
    BG_ELEVATED = '#21262d'      # Hover states, menus
    BG_CANVAS = '#ffffff'        # Page rendering canvas (white)

    # ── Text Colors ──
    TEXT_PRIMARY = '#e6edf3'     # Main text
    TEXT_SECONDARY = '#8b949e'   # Secondary text
    TEXT_MUTED = '#484f58'       # Muted text
    TEXT_LINK = '#58a6ff'        # Links

    # ── Accent Colors ──
    ACCENT = '#1f6feb'           # Primary accent
    ACCENT_HOVER = '#388bfd'     # Accent hover
    ACCENT_GLOW = '#1f6feb33'   # Accent glow/shadow

    # ── Border Colors ──
    BORDER = '#30363d'           # Standard border
    BORDER_SUBTLE = '#21262d'    # Subtle border
    BORDER_ACTIVE = '#1f6feb'    # Active/focused border

    # ── Status Colors ──
    SUCCESS = '#3fb950'
    WARNING = '#d29922'
    ERROR = '#f85149'
    INFO = '#58a6ff'

    # ── Tab Colors ──
    TAB_ACTIVE_BG = '#0d1117'
    TAB_INACTIVE_BG = '#161b22'
    TAB_HOVER_BG = '#1c2128'
    TAB_BORDER = '#30363d'
    TAB_CLOSE_HOVER = '#f8514933'

    # ── Button Colors ──
    BTN_BG = '#21262d'
    BTN_HOVER = '#30363d'
    BTN_ACTIVE = '#484f58'
    BTN_TEXT = '#e6edf3'

    # ── Toolbar ──
    TOOLBAR_BG = '#161b22'
    URL_BAR_BG = '#0d1117'
    URL_BAR_BORDER = '#30363d'
    URL_BAR_FOCUS_BORDER = '#1f6feb'
    URL_BAR_TEXT = '#e6edf3'

    # ── Status Bar ──
    STATUS_BAR_BG = '#161b22'
    STATUS_BAR_TEXT = '#8b949e'

    # ── Loading ──
    LOADING_BG = '#1f6feb'
    LOADING_TRACK = '#30363d'

    # ── Scrollbar ──
    SCROLLBAR_BG = '#161b22'
    SCROLLBAR_THUMB = '#484f58'
    SCROLLBAR_THUMB_HOVER = '#6e7681'

    # ── Fonts ──
    FONT_FAMILY = 'Helvetica'
    FONT_MONO = 'Courier'
    FONT_SIZE_NORMAL = 13
    FONT_SIZE_SMALL = 11
    FONT_SIZE_TINY = 9
    FONT_SIZE_TAB = 12

    # ── Sizes ──
    TOOLBAR_HEIGHT = 44
    TAB_BAR_HEIGHT = 36
    TAB_WIDTH = 200
    TAB_MIN_WIDTH = 100
    STATUS_BAR_HEIGHT = 24
    BUTTON_SIZE = 32
    URL_BAR_HEIGHT = 30
    CORNER_RADIUS = 6

    # ── Padding ──
    TOOLBAR_PADDING = 8
    TAB_PADDING_H = 12
    TAB_PADDING_V = 6

    # ── Icons (Unicode) ──
    ICON_BACK = '◀'
    ICON_FORWARD = '▶'
    ICON_RELOAD = '⟳'
    ICON_HOME = '⌂'
    ICON_NEW_TAB = '+'
    ICON_CLOSE_TAB = '×'
    ICON_LOADING = '⟳'
    ICON_SECURE = '🔒'
    ICON_INSECURE = '⚠'
    ICON_MENU = '☰'

    # ── Welcome Page ──
    HOME_URL = 'scratch://home'
    DEFAULT_TITLE = 'New Tab'
