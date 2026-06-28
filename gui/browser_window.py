"""
Browser Window — Main GUI for the Scratch Browser.

Implements:
- Tab bar with multiple tabs
- Navigation toolbar (back, forward, reload, home, URL bar)
- Content canvas with rendering
- Scroll handling
- Link click handling
- Right-click context menu
- View source
- Status bar
"""

import tkinter as tk
import tkinter.font as tkfont
from gui.theme import Theme
from gui.tab import Tab
from engine.renderer import Renderer


class BrowserWindow:
    """
    The main browser window containing the tab bar, toolbar,
    canvas, and status bar.
    """

    def __init__(self, root, initial_url=None):
        self.root = root
        self.tabs = []
        self.active_tab_index = -1

        # Configure window
        self.root.title('Scratch Browser')
        self.root.geometry('1100x750')
        self.root.minsize(600, 400)
        self.root.configure(bg=Theme.BG_PRIMARY)

        # Try to set dark title bar on macOS
        try:
            self.root.tk.call('tk::unsupported::MacWindowStyle', 'style',
                              self.root._w, 'document', 'dark')
        except Exception:
            pass

        # Build UI
        self._build_ui()

        # Create renderer
        self.renderer = Renderer(self.canvas)

        # Bind events
        self._bind_events()

        # Open initial tab
        url = initial_url or Theme.HOME_URL
        self.new_tab(url)

    # ═══════════════════════════════════════════════════════════════════
    # UI Construction
    # ═══════════════════════════════════════════════════════════════════

    def _build_ui(self):
        """Build the complete browser UI."""
        # ── Tab Bar ──
        self.tab_bar = tk.Canvas(
            self.root, height=Theme.TAB_BAR_HEIGHT,
            bg=Theme.BG_SECONDARY, highlightthickness=0,
            bd=0
        )
        self.tab_bar.pack(fill=tk.X, side=tk.TOP)

        # ── Toolbar ──
        self.toolbar = tk.Frame(
            self.root, bg=Theme.TOOLBAR_BG,
            height=Theme.TOOLBAR_HEIGHT
        )
        self.toolbar.pack(fill=tk.X, side=tk.TOP)
        self.toolbar.pack_propagate(False)

        self._build_toolbar()

        # ── Toolbar border ──
        tk.Frame(self.root, bg=Theme.BORDER, height=1).pack(fill=tk.X, side=tk.TOP)

        # ── Content Frame ──
        self.content_frame = tk.Frame(self.root, bg=Theme.BG_CANVAS)
        self.content_frame.pack(fill=tk.BOTH, expand=True, side=tk.TOP)

        # ── Canvas (page rendering area) ──
        self.canvas = tk.Canvas(
            self.content_frame,
            bg='#ffffff',
            highlightthickness=0,
            bd=0,
            cursor='arrow'
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # ── Scrollbar ──
        self.scrollbar = tk.Canvas(
            self.content_frame, width=10,
            bg=Theme.SCROLLBAR_BG, highlightthickness=0, bd=0
        )
        # Will be shown/hidden based on content

        # ── Status Bar ──
        self.status_bar = tk.Frame(
            self.root, bg=Theme.STATUS_BAR_BG,
            height=Theme.STATUS_BAR_HEIGHT
        )
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_bar.pack_propagate(False)

        self.status_label = tk.Label(
            self.status_bar, text='Ready',
            bg=Theme.STATUS_BAR_BG, fg=Theme.STATUS_BAR_TEXT,
            font=(Theme.FONT_FAMILY, Theme.FONT_SIZE_TINY),
            anchor='w', padx=10
        )
        self.status_label.pack(fill=tk.X, expand=True)

        # ── Loading bar ──
        self.loading_bar = tk.Canvas(
            self.root, height=3, bg=Theme.BG_PRIMARY,
            highlightthickness=0, bd=0
        )
        self.loading_active = False

    def _build_toolbar(self):
        """Build the navigation toolbar."""
        pad = Theme.TOOLBAR_PADDING

        # Button container
        btn_frame = tk.Frame(self.toolbar, bg=Theme.TOOLBAR_BG)
        btn_frame.pack(side=tk.LEFT, padx=(pad, 0), pady=pad)

        # Back button
        self.btn_back = self._create_nav_button(btn_frame, Theme.ICON_BACK, self._on_back)
        self.btn_back.pack(side=tk.LEFT, padx=2)

        # Forward button
        self.btn_forward = self._create_nav_button(btn_frame, Theme.ICON_FORWARD, self._on_forward)
        self.btn_forward.pack(side=tk.LEFT, padx=2)

        # Reload button
        self.btn_reload = self._create_nav_button(btn_frame, Theme.ICON_RELOAD, self._on_reload)
        self.btn_reload.pack(side=tk.LEFT, padx=2)

        # Home button
        self.btn_home = self._create_nav_button(btn_frame, Theme.ICON_HOME, self._on_home)
        self.btn_home.pack(side=tk.LEFT, padx=2)

        # URL Bar
        self.url_var = tk.StringVar()
        url_frame = tk.Frame(self.toolbar, bg=Theme.URL_BAR_BORDER, padx=1, pady=1)
        url_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=pad, pady=pad)

        self.url_entry = tk.Entry(
            url_frame, textvariable=self.url_var,
            bg=Theme.URL_BAR_BG, fg=Theme.URL_BAR_TEXT,
            font=(Theme.FONT_FAMILY, Theme.FONT_SIZE_NORMAL),
            insertbackground=Theme.TEXT_PRIMARY,
            relief=tk.FLAT, bd=5,
            selectbackground=Theme.ACCENT,
            selectforeground='#ffffff'
        )
        self.url_entry.pack(fill=tk.X, expand=True)
        self.url_entry.bind('<Return>', self._on_url_enter)
        self.url_entry.bind('<FocusIn>', self._on_url_focus_in)
        self.url_entry.bind('<FocusOut>', self._on_url_focus_out)

        self.url_frame = url_frame

        # Menu button
        self.btn_menu = self._create_nav_button(
            self.toolbar, Theme.ICON_MENU, self._on_menu
        )
        self.btn_menu.pack(side=tk.RIGHT, padx=pad, pady=pad)

    def _create_nav_button(self, parent, text, command):
        """Create a navigation button with hover effects."""
        btn = tk.Label(
            parent, text=text,
            bg=Theme.BTN_BG, fg=Theme.BTN_TEXT,
            font=(Theme.FONT_FAMILY, 14),
            width=2, height=1,
            cursor='hand2',
            relief=tk.FLAT
        )

        def on_enter(e):
            btn.configure(bg=Theme.BTN_HOVER)

        def on_leave(e):
            btn.configure(bg=Theme.BTN_BG)

        def on_click(e):
            btn.configure(bg=Theme.BTN_ACTIVE)
            self.root.after(100, lambda: btn.configure(bg=Theme.BTN_HOVER))
            command()

        btn.bind('<Enter>', on_enter)
        btn.bind('<Leave>', on_leave)
        btn.bind('<Button-1>', on_click)

        return btn

    # ═══════════════════════════════════════════════════════════════════
    # Tab Bar
    # ═══════════════════════════════════════════════════════════════════

    def _draw_tab_bar(self):
        """Redraw the tab bar."""
        self.tab_bar.delete('all')

        bar_width = self.tab_bar.winfo_width()
        bar_height = Theme.TAB_BAR_HEIGHT

        # Draw background
        self.tab_bar.create_rectangle(
            0, 0, bar_width, bar_height,
            fill=Theme.BG_SECONDARY, outline=''
        )

        # Bottom border
        self.tab_bar.create_line(
            0, bar_height - 1, bar_width, bar_height - 1,
            fill=Theme.BORDER
        )

        if not self.tabs:
            return

        # Calculate tab width
        new_tab_btn_width = 36
        available_width = bar_width - new_tab_btn_width - 10
        tab_width = min(Theme.TAB_WIDTH, max(Theme.TAB_MIN_WIDTH,
                        available_width / max(1, len(self.tabs))))

        for i, tab in enumerate(self.tabs):
            x = i * tab_width
            is_active = i == self.active_tab_index

            # Tab background
            if is_active:
                self.tab_bar.create_rectangle(
                    x, 2, x + tab_width, bar_height,
                    fill=Theme.TAB_ACTIVE_BG, outline=''
                )
                # Active tab top accent line
                self.tab_bar.create_rectangle(
                    x + 2, 0, x + tab_width - 2, 2,
                    fill=Theme.ACCENT, outline=''
                )
            else:
                self.tab_bar.create_rectangle(
                    x, 2, x + tab_width, bar_height - 1,
                    fill=Theme.TAB_INACTIVE_BG, outline=''
                )

            # Tab border (right side)
            self.tab_bar.create_line(
                x + tab_width, 4, x + tab_width, bar_height - 4,
                fill=Theme.TAB_BORDER
            )

            # Tab title
            title = tab.title[:20] + '…' if len(tab.title) > 20 else tab.title
            text_color = Theme.TEXT_PRIMARY if is_active else Theme.TEXT_SECONDARY
            self.tab_bar.create_text(
                x + 12, bar_height / 2,
                text=title, fill=text_color,
                font=(Theme.FONT_FAMILY, Theme.FONT_SIZE_TAB),
                anchor='w', width=tab_width - 40
            )

            # Loading indicator
            if tab.is_loading:
                self.tab_bar.create_text(
                    x + tab_width - 22, bar_height / 2,
                    text=Theme.ICON_LOADING, fill=Theme.ACCENT,
                    font=(Theme.FONT_FAMILY, 11)
                )
            else:
                # Close button
                close_id = self.tab_bar.create_text(
                    x + tab_width - 22, bar_height / 2,
                    text=Theme.ICON_CLOSE_TAB,
                    fill=Theme.TEXT_MUTED,
                    font=(Theme.FONT_FAMILY, 14),
                    tags=f'close_{i}'
                )

        # New Tab button
        nt_x = len(self.tabs) * tab_width + 8
        self.tab_bar.create_text(
            nt_x + 14, bar_height / 2,
            text=Theme.ICON_NEW_TAB,
            fill=Theme.TEXT_SECONDARY,
            font=(Theme.FONT_FAMILY, 16),
            tags='new_tab'
        )

        # Store tab width for click handling
        self._tab_width = tab_width

    # ═══════════════════════════════════════════════════════════════════
    # Tab Management
    # ═══════════════════════════════════════════════════════════════════

    def new_tab(self, url=None):
        """Open a new tab."""
        tab = Tab(url or Theme.HOME_URL)
        self.tabs.append(tab)
        self.active_tab_index = len(self.tabs) - 1
        self._load_active_tab()

    def close_tab(self, index):
        """Close a tab by index."""
        if len(self.tabs) <= 1:
            # Don't close the last tab — navigate to home instead
            self.tabs[0].navigate(Theme.HOME_URL)
            self._load_active_tab()
            return

        self.tabs.pop(index)
        if self.active_tab_index >= len(self.tabs):
            self.active_tab_index = len(self.tabs) - 1
        self._draw_tab_bar()
        self._render_active_tab()
        self._update_toolbar()

    def switch_tab(self, index):
        """Switch to a tab by index."""
        if 0 <= index < len(self.tabs):
            self.active_tab_index = index
            self._draw_tab_bar()
            self._render_active_tab()
            self._update_toolbar()

    @property
    def active_tab(self):
        """Get the currently active tab."""
        if 0 <= self.active_tab_index < len(self.tabs):
            return self.tabs[self.active_tab_index]
        return None

    # ═══════════════════════════════════════════════════════════════════
    # Loading & Rendering
    # ═══════════════════════════════════════════════════════════════════

    def _load_active_tab(self):
        """Load the active tab's page and render it."""
        tab = self.active_tab
        if tab is None:
            return

        self._update_toolbar()
        self._draw_tab_bar()
        self._set_status(f'Loading {tab.url}...')
        self._show_loading()

        # Load in a separate thread to keep UI responsive
        def do_load():
            vw = self.canvas.winfo_width() or 800
            vh = self.canvas.winfo_height() or 600
            tab.load(viewport_width=vw, viewport_height=vh)
            # Schedule UI update on main thread
            self.root.after(0, self._on_load_complete)

        import threading
        thread = threading.Thread(target=do_load, daemon=True)
        thread.start()

    def _on_load_complete(self):
        """Called when page loading is complete."""
        self._hide_loading()
        tab = self.active_tab
        if tab is None:
            return

        self._draw_tab_bar()
        self._render_active_tab()
        self._update_toolbar()

        if tab.error:
            self._set_status(f'Error: {tab.error}')
        else:
            self._set_status('Done')

    def _render_active_tab(self):
        """Render the active tab's paint commands to the canvas."""
        tab = self.active_tab
        if tab is None:
            self.canvas.delete('all')
            return

        # Get canvas background from page
        # Per CSS spec: html bg → if transparent, use body bg → else white
        bg_color = '#ffffff'
        if tab.styled_tree:
            from engine.css_parser import parse_color
            from engine.dom import Element

            bg = tab.styled_tree.get('background-color', 'transparent')
            if bg and bg != 'transparent':
                color = parse_color(bg)
                if color:
                    bg_color = color.to_hex()
            else:
                # Propagate body's background to canvas
                for child in tab.styled_tree.children:
                    if (hasattr(child, 'node') and isinstance(child.node, Element)
                            and child.node.tag_name == 'body'):
                        body_bg = child.get('background-color', 'transparent')
                        if body_bg and body_bg != 'transparent':
                            color = parse_color(body_bg)
                            if color:
                                bg_color = color.to_hex()
                        break

        self.canvas.configure(bg=bg_color)

        vh = self.canvas.winfo_height() or 600
        self.renderer.render(tab.paint_commands, tab.scroll_y, vh)

        self._draw_scrollbar()

    def _draw_scrollbar(self):
        """Draw a custom scrollbar overlay on the canvas."""
        tab = self.active_tab
        if tab is None:
            return

        vh = self.canvas.winfo_height() or 600
        if tab.content_height <= vh:
            return

        canvas_width = self.canvas.winfo_width() or 800
        scrollbar_x = canvas_width - 8
        scrollbar_height = vh

        # Thumb
        visible_ratio = vh / tab.content_height
        thumb_height = max(30, scrollbar_height * visible_ratio)
        scroll_ratio = tab.scroll_y / max(1, tab.content_height - vh)
        thumb_y = scroll_ratio * (scrollbar_height - thumb_height)

        # Draw thumb
        self.canvas.create_rectangle(
            scrollbar_x, thumb_y,
            scrollbar_x + 6, thumb_y + thumb_height,
            fill=Theme.SCROLLBAR_THUMB, outline='',
            tags='scrollbar'
        )

    # ═══════════════════════════════════════════════════════════════════
    # Toolbar Updates
    # ═══════════════════════════════════════════════════════════════════

    def _update_toolbar(self):
        """Update the toolbar state (URL bar, button states)."""
        tab = self.active_tab
        if tab is None:
            return

        # Update URL bar
        self.url_var.set(tab.url)

        # Update button states
        back_fg = Theme.BTN_TEXT if tab.can_go_back else Theme.TEXT_MUTED
        fwd_fg = Theme.BTN_TEXT if tab.can_go_forward else Theme.TEXT_MUTED
        self.btn_back.configure(fg=back_fg)
        self.btn_forward.configure(fg=fwd_fg)

        # Update window title
        self.root.title(f'{tab.title} — Scratch Browser')

    def _set_status(self, text):
        """Update the status bar text."""
        self.status_label.configure(text=text)

    def _show_loading(self):
        """Show loading indicator."""
        self.loading_active = True
        self.loading_bar.pack(fill=tk.X, side=tk.TOP, before=self.content_frame)
        self._animate_loading()

    def _hide_loading(self):
        """Hide loading indicator."""
        self.loading_active = False
        self.loading_bar.pack_forget()

    def _animate_loading(self):
        """Animate the loading bar."""
        if not self.loading_active:
            return

        bar_width = self.loading_bar.winfo_width() or 800
        self.loading_bar.delete('all')

        # Animated progress bar
        import time
        t = time.time() % 2.0
        progress = t / 2.0
        bar_x = progress * bar_width * 1.5 - bar_width * 0.25
        bar_w = bar_width * 0.3

        self.loading_bar.create_rectangle(
            bar_x, 0, bar_x + bar_w, 3,
            fill=Theme.ACCENT, outline=''
        )

        self.root.after(30, self._animate_loading)

    # ═══════════════════════════════════════════════════════════════════
    # Event Handlers
    # ═══════════════════════════════════════════════════════════════════

    def _bind_events(self):
        """Bind all event handlers."""
        # Canvas events
        self.canvas.bind('<MouseWheel>', self._on_scroll)          # macOS/Windows
        self.canvas.bind('<Button-4>', self._on_scroll_up)         # Linux
        self.canvas.bind('<Button-5>', self._on_scroll_down)       # Linux
        self.canvas.bind('<Button-1>', self._on_canvas_click)
        self.canvas.bind('<Motion>', self._on_canvas_motion)
        self.canvas.bind('<Button-2>', self._on_context_menu)      # Middle click
        self.canvas.bind('<Button-3>', self._on_context_menu)      # Right click

        # macOS right-click
        if self.root.tk.call('tk', 'windowingsystem') == 'aqua':
            self.canvas.bind('<Button-2>', self._on_context_menu)
            self.canvas.bind('<Control-Button-1>', self._on_context_menu)

        # Tab bar events
        self.tab_bar.bind('<Button-1>', self._on_tab_bar_click)
        self.tab_bar.bind('<Configure>', lambda e: self._draw_tab_bar())

        # Keyboard shortcuts
        self.root.bind('<Command-t>', lambda e: self.new_tab())
        self.root.bind('<Control-t>', lambda e: self.new_tab())
        self.root.bind('<Command-w>', lambda e: self.close_tab(self.active_tab_index))
        self.root.bind('<Control-w>', lambda e: self.close_tab(self.active_tab_index))
        self.root.bind('<Command-l>', lambda e: self._focus_url_bar())
        self.root.bind('<Control-l>', lambda e: self._focus_url_bar())
        self.root.bind('<Command-r>', lambda e: self._on_reload())
        self.root.bind('<Control-r>', lambda e: self._on_reload())
        self.root.bind('<Command-u>', lambda e: self._on_view_source())
        self.root.bind('<Control-u>', lambda e: self._on_view_source())
        self.root.bind('<Command-Left>', lambda e: self._on_back())
        self.root.bind('<Alt-Left>', lambda e: self._on_back())
        self.root.bind('<Command-Right>', lambda e: self._on_forward())
        self.root.bind('<Alt-Right>', lambda e: self._on_forward())

        # Window resize
        self.canvas.bind('<Configure>', self._on_resize)

        # Page Up/Down, Arrow keys for scrolling
        self.root.bind('<Up>', lambda e: self._scroll_by(-40))
        self.root.bind('<Down>', lambda e: self._scroll_by(40))
        self.root.bind('<Prior>', lambda e: self._scroll_by(-300))  # Page Up
        self.root.bind('<Next>', lambda e: self._scroll_by(300))    # Page Down
        self.root.bind('<Home>', lambda e: self._scroll_to_top())
        self.root.bind('<End>', lambda e: self._scroll_to_bottom())
        self.root.bind('<space>', self._on_space)

    def _on_scroll(self, event):
        """Handle mouse wheel scrolling."""
        # macOS sends delta in units of 1, Windows/Linux in units of 120
        if abs(event.delta) > 10:
            delta = -event.delta  # Windows
        else:
            delta = -event.delta * 30  # macOS

        self._scroll_by(delta)

    def _on_scroll_up(self, event):
        self._scroll_by(-60)

    def _on_scroll_down(self, event):
        self._scroll_by(60)

    def _scroll_by(self, delta):
        """Scroll by a number of pixels."""
        tab = self.active_tab
        if tab is None:
            return
        tab.scroll(delta)
        self._render_active_tab()

    def _scroll_to_top(self):
        tab = self.active_tab
        if tab:
            tab.scroll_y = 0
            self._render_active_tab()

    def _scroll_to_bottom(self):
        tab = self.active_tab
        if tab:
            vh = self.canvas.winfo_height() or 600
            tab.scroll_y = max(0, tab.content_height - vh)
            self._render_active_tab()

    def _on_space(self, event):
        """Space to scroll down (unless URL bar is focused)."""
        if self.root.focus_get() != self.url_entry:
            self._scroll_by(200)
            return 'break'

    def _on_canvas_click(self, event):
        """Handle clicks on the canvas (for links)."""
        tab = self.active_tab
        if tab is None:
            return

        href = tab.get_link_at(event.x, event.y)
        if href:
            resolved = tab.resolve_link(href)
            if resolved:
                tab.navigate(resolved)
                self._load_active_tab()

    def _on_canvas_motion(self, event):
        """Handle mouse motion on canvas (cursor changes, status bar)."""
        tab = self.active_tab
        if tab is None:
            return

        href = tab.get_link_at(event.x, event.y)
        if href:
            self.canvas.configure(cursor='hand2')
            resolved = tab.resolve_link(href)
            self._set_status(resolved or href)
        else:
            self.canvas.configure(cursor='arrow')
            if not tab.is_loading:
                self._set_status('Ready')

    def _on_tab_bar_click(self, event):
        """Handle clicks on the tab bar."""
        if not self.tabs:
            return

        tab_width = getattr(self, '_tab_width', Theme.TAB_WIDTH)

        # Check if clicked on a tab
        tab_index = int(event.x / tab_width)
        if tab_index < len(self.tabs):
            # Check if clicked on close button
            close_x = (tab_index + 1) * tab_width - 22
            if abs(event.x - close_x) < 12 and abs(event.y - Theme.TAB_BAR_HEIGHT / 2) < 12:
                self.close_tab(tab_index)
            else:
                self.switch_tab(tab_index)
        elif event.x > len(self.tabs) * tab_width:
            # Clicked on new tab area
            self.new_tab()

    def _on_url_enter(self, event):
        """Handle Enter in the URL bar."""
        url = self.url_var.get().strip()
        if not url:
            return

        # Add scheme if missing
        if not url.startswith(('http://', 'https://', 'file://', 'data:', 'scratch://', 'view-source:')):
            if '.' in url or ':' in url:
                url = 'http://' + url
            else:
                url = 'http://' + url

        tab = self.active_tab
        if tab:
            tab.navigate(url)
            self._load_active_tab()

        # Unfocus URL bar
        self.canvas.focus_set()

    def _on_url_focus_in(self, event):
        """URL bar gained focus."""
        self.url_frame.configure(bg=Theme.URL_BAR_FOCUS_BORDER)
        self.url_entry.select_range(0, tk.END)

    def _on_url_focus_out(self, event):
        """URL bar lost focus."""
        self.url_frame.configure(bg=Theme.URL_BAR_BORDER)

    def _focus_url_bar(self):
        """Focus the URL bar and select all text."""
        self.url_entry.focus_set()
        self.url_entry.select_range(0, tk.END)

    def _on_back(self):
        """Navigate back."""
        tab = self.active_tab
        if tab and tab.go_back():
            self._load_active_tab()

    def _on_forward(self):
        """Navigate forward."""
        tab = self.active_tab
        if tab and tab.go_forward():
            self._load_active_tab()

    def _on_reload(self):
        """Reload the current page."""
        self._load_active_tab()

    def _on_home(self):
        """Navigate to home page."""
        tab = self.active_tab
        if tab:
            tab.navigate(Theme.HOME_URL)
            self._load_active_tab()

    def _on_resize(self, event):
        """Handle window resize — re-layout and re-render."""
        tab = self.active_tab
        if tab and not tab.is_loading and tab.document:
            # Re-run layout with new viewport size
            from engine.style import build_style_tree
            from engine.layout import build_layout_tree
            from engine.paint import paint as do_paint

            vw = event.width or 800
            vh = event.height or 600

            try:
                if tab.styled_tree:
                    tab.layout_tree = build_layout_tree(tab.styled_tree, vw, vh)
                    tab.paint_commands, tab.clickable_regions = do_paint(tab.layout_tree)
                    tab.viewport_width = vw
                    tab.viewport_height = vh
                    tab._compute_content_height()
                    self._render_active_tab()
            except Exception:
                pass

    def _on_context_menu(self, event):
        """Show right-click context menu."""
        menu = tk.Menu(self.root, tearoff=0,
                       bg=Theme.BG_ELEVATED, fg=Theme.TEXT_PRIMARY,
                       activebackground=Theme.ACCENT,
                       activeforeground='#ffffff',
                       font=(Theme.FONT_FAMILY, Theme.FONT_SIZE_NORMAL))

        tab = self.active_tab

        menu.add_command(label='← Back', command=self._on_back,
                        state='normal' if tab and tab.can_go_back else 'disabled')
        menu.add_command(label='→ Forward', command=self._on_forward,
                        state='normal' if tab and tab.can_go_forward else 'disabled')
        menu.add_command(label='⟳ Reload', command=self._on_reload)
        menu.add_separator()
        menu.add_command(label='View Page Source', command=self._on_view_source)
        menu.add_separator()

        # Check if right-clicked on a link
        if tab:
            href = tab.get_link_at(event.x, event.y)
            if href:
                resolved = tab.resolve_link(href)
                menu.add_command(
                    label='Open Link in New Tab',
                    command=lambda: self.new_tab(resolved)
                )
                menu.add_separator()

        menu.add_command(label='New Tab', command=self.new_tab)

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _on_view_source(self):
        """View the page source."""
        tab = self.active_tab
        if tab and tab.url and not tab.url.startswith('view-source:'):
            self.new_tab(f'view-source:{tab.url}')

    def _on_menu(self):
        """Show the main menu."""
        menu = tk.Menu(self.root, tearoff=0,
                       bg=Theme.BG_ELEVATED, fg=Theme.TEXT_PRIMARY,
                       activebackground=Theme.ACCENT,
                       activeforeground='#ffffff',
                       font=(Theme.FONT_FAMILY, Theme.FONT_SIZE_NORMAL))

        menu.add_command(label='New Tab          ⌘T', command=self.new_tab)
        menu.add_command(label='Close Tab        ⌘W',
                        command=lambda: self.close_tab(self.active_tab_index))
        menu.add_separator()
        menu.add_command(label='View Source      ⌘U', command=self._on_view_source)
        menu.add_separator()
        menu.add_command(label='About Scratch Browser', command=self._show_about)

        try:
            menu.tk_popup(
                self.btn_menu.winfo_rootx(),
                self.btn_menu.winfo_rooty() + self.btn_menu.winfo_height()
            )
        finally:
            menu.grab_release()

    def _show_about(self):
        """Show about dialog."""
        self.new_tab('scratch://home')

    # ═══════════════════════════════════════════════════════════════════
    # Utilities
    # ═══════════════════════════════════════════════════════════════════

    def navigate_to(self, url):
        """Public method to navigate the active tab to a URL."""
        tab = self.active_tab
        if tab:
            tab.navigate(url)
            self._load_active_tab()
