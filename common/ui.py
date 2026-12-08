import pygame

THEME = {
    'bg': (242, 248, 255),
    'panel': (255, 255, 255),
    'card': (236, 244, 255),
    'card_hover': (214, 232, 255),
    'border': (190, 212, 240),
    'text': (45, 65, 95),
    'muted': (105, 125, 155),
    'accent': (66, 146, 240),
    'accent_hover': (96, 168, 250),
    'ok': (40, 170, 110),
    'warn': (222, 135, 20),
    'danger': (230, 80, 95),
    'row_alt': (244, 249, 255),
    'header': (222, 236, 255),
}

_FONTS = {}


def font(size=16, bold=False):
    key = (size, bold)
    if key not in _FONTS:
        _FONTS[key] = pygame.font.SysFont('segoeui,arial,sans-serif', size, bold=bold)
    return _FONTS[key]


def draw_rect(surface, rect, color, radius=8, border=0, border_color=None):
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if border and border_color:
        pygame.draw.rect(surface, border_color, rect, width=border, border_radius=radius)


def clip_text(txt, fnt, max_w):
    s = str(txt)
    if fnt.size(s)[0] <= max_w:
        return s
    while len(s) > 1 and fnt.size(s + '…')[0] > max_w:
        s = s[:-1]
    return s + '…'


class TextLabel:
    def __init__(self, rect, text='', size=16, color=None, bold=False, align='left'):
        self.rect = pygame.Rect(rect)
        self.text, self.size, self.bold, self.align = text, size, bold, align
        self.color = color or THEME['text']

    def draw(self, surface):
        if not self.text:
            return
        f = font(self.size, self.bold)
        s = clip_text(self.text, f, max(10, self.rect.w))
        img = f.render(s, True, self.color)
        y = self.rect.y + (self.rect.h - img.get_height()) // 2
        if self.align == 'center':
            x = self.rect.x + (self.rect.w - img.get_width()) // 2
        elif self.align == 'right':
            x = self.rect.right - img.get_width()
        else:
            x = self.rect.x
        surface.blit(img, (x, y))


class Button:
    def __init__(self, rect, text, on_click=None, color=None, hover=None, text_color=None, size=15, bold=True):
        self.rect = pygame.Rect(rect)
        self.text, self.on_click = text, on_click
        self.color = color or THEME['card']
        self.hover = hover or THEME['card_hover']
        self.text_color = text_color or THEME['text']
        self.size, self.bold = size, bold
        self.enabled, self._hovered = True, False

    def handle(self, event):
        if event.type == pygame.MOUSEMOTION:
            self._hovered = self.rect.collidepoint(event.pos)
        elif self.enabled and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                if self.on_click:
                    self.on_click()
                return True
        return False

    def draw(self, surface):
        c = self.hover if (self.enabled and self._hovered) else self.color
        if not self.enabled:
            c = tuple(max(15, v - 14) for v in self.color)
        draw_rect(surface, self.rect, c, radius=7, border=1, border_color=THEME['border'])
        tc = self.text_color if self.enabled else THEME['muted']
        TextLabel(self.rect.inflate(-10, 0), self.text, self.size, tc, self.bold, 'center').draw(surface)


class Selector:
    def __init__(self, rect, options, index=0, on_change=None, label=''):
        self.rect = pygame.Rect(rect)
        self.options = list(options)
        self.index = max(0, min(index, len(self.options) - 1)) if self.options else 0
        self.on_change, self.label = on_change, label
        self.open = False
        self._hovered = -1

    @property
    def value(self):
        return self.options[self.index] if self.options else None

    def set_options(self, options, keep_value=True):
        cur = self.value
        self.options = list(options)
        if keep_value and cur in self.options:
            self.index = self.options.index(cur)
        else:
            self.index = 0 if self.options else -1

    def _item_rect(self, i):
        return pygame.Rect(self.rect.x, self.rect.bottom + 2 + i * 30, self.rect.w, 30)

    def handle(self, event):
        if not self.options:
            return False
        if event.type == pygame.MOUSEMOTION:
            self._hovered = next((i for i in range(len(self.options)) if self.open and self._item_rect(i).collidepoint(event.pos)), -1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.open:
                for i in range(len(self.options)):
                    if self._item_rect(i).collidepoint(event.pos):
                        self.index, self.open = i, False
                        if self.on_change:
                            self.on_change(self.value)
                        return True
                self.open = False
                return self.rect.collidepoint(event.pos)
            if self.rect.collidepoint(event.pos):
                self.open = not self.open
                return True
        return False

    def draw(self, surface):
        draw_rect(surface, self.rect, THEME['card'], radius=7, border=1, border_color=THEME['accent'] if self.open else THEME['border'])
        txt = f'{self.label}: {self.value}' if self.label else str(self.value or '')
        TextLabel((self.rect.x + 10, self.rect.y, self.rect.w - 30, self.rect.h), txt, 14, THEME['text']).draw(surface)
        cx, cy = self.rect.right - 15, self.rect.centery
        pts = [(cx - 5, cy - 2), (cx + 5, cy - 2), (cx, cy + 4)]
        pygame.draw.polygon(surface, THEME['muted'], pts)

    def draw_overlay(self, surface):
        if not self.open or not self.options:
            return
        box = pygame.Rect(self.rect.x, self.rect.bottom + 2, self.rect.w, len(self.options) * 30)
        draw_rect(surface, box, THEME['panel'], radius=7, border=1, border_color=THEME['accent'])
        for i, opt in enumerate(self.options):
            r = self._item_rect(i)
            if i == self._hovered or i == self.index:
                draw_rect(surface, r.inflate(-4, -2), THEME['card_hover'] if i == self._hovered else THEME['header'], radius=5)
            TextLabel(r.inflate(-14, 0), str(opt), 14, THEME['text']).draw(surface)


class Slider:
    def __init__(self, rect, min_val, max_val, value, step=1, label='', fmt=None, on_change=None):
        self.rect = pygame.Rect(rect)
        self.min_val, self.max_val, self.step = min_val, max_val, step
        self.value = value
        self.label, self.fmt, self.on_change = label, fmt, on_change
        self.dragging = False

    def _set_from_x(self, x):
        t = max(0.0, min(1.0, (x - self.rect.x) / max(1, self.rect.w)))
        raw = self.min_val + t * (self.max_val - self.min_val)
        v = round(raw / self.step) * self.step
        v = max(self.min_val, min(self.max_val, int(v) if isinstance(self.step, int) and isinstance(self.min_val, int) else round(v, 3)))
        if v != self.value:
            self.value = v
            if self.on_change:
                self.on_change(self.value)

    def handle(self, event):
        hit = self.rect.inflate(10, 18)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and hit.collidepoint(event.pos):
            self.dragging = True
            self._set_from_x(event.pos[0])
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        if event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_x(event.pos[0])
            return True
        return False

    def draw(self, surface):
        val_txt = self.fmt(self.value) if self.fmt else str(self.value)
        lbl = f'{self.label}: {val_txt}' if self.label else val_txt
        TextLabel((self.rect.x, self.rect.y - 20, self.rect.w, 18), lbl, 13, THEME['muted']).draw(surface)
        cy = self.rect.centery
        pygame.draw.line(surface, THEME['border'], (self.rect.x, cy), (self.rect.right, cy), 4)
        span = max(1e-9, self.max_val - self.min_val)
        t = (self.value - self.min_val) / span
        kx = int(self.rect.x + t * self.rect.w)
        pygame.draw.line(surface, THEME['accent'], (self.rect.x, cy), (kx, cy), 4)
        pygame.draw.circle(surface, THEME['text'], (kx, cy), 7)
        pygame.draw.circle(surface, THEME['accent'], (kx, cy), 5)


class TabBar:
    def __init__(self, rect, tabs, active=0, on_change=None):
        self.rect = pygame.Rect(rect)
        self.tabs, self.active, self.on_change = list(tabs), active, on_change

    def _tab_rect(self, i):
        w = self.rect.w / max(1, len(self.tabs))
        return pygame.Rect(int(self.rect.x + i * w), self.rect.y, int(w) - 4, self.rect.h)

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i in range(len(self.tabs)):
                if self._tab_rect(i).collidepoint(event.pos):
                    if i != self.active:
                        self.active = i
                        if self.on_change:
                            self.on_change(i)
                    return True
        return False

    def draw(self, surface):
        for i, name in enumerate(self.tabs):
            r = self._tab_rect(i)
            act = i == self.active
            draw_rect(surface, r, THEME['accent'] if act else THEME['card'], radius=7, border=1, border_color=THEME['border'])
            TextLabel(r.inflate(-8, 0), name, 14, (255, 255, 255) if act else THEME['text'], True, 'center').draw(surface)


class TableView:
    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.df = None
        self.scroll_y = 0
        self.row_h = 28

    def set_df(self, df):
        self.df = df
        self.scroll_y = 0

    def handle(self, event):
        if self.df is None or self.df.empty:
            return False
        if event.type == pygame.MOUSEWHEEL and self.rect.collidepoint(pygame.mouse.get_pos()):
            max_scroll = max(0, len(self.df) * self.row_h - (self.rect.h - self.row_h))
            self.scroll_y = max(0, min(max_scroll, self.scroll_y - event.y * 32))
            return True
        return False

    def _fmt(self, v):
        if isinstance(v, float):
            return f'{v:.4f}' if abs(v) < 100 else f'{v:.2f}'
        return str(v)

    def draw(self, surface):
        draw_rect(surface, self.rect, THEME['panel'], radius=8, border=1, border_color=THEME['border'])
        if self.df is None or self.df.empty:
            TextLabel(self.rect, 'Chưa có dữ liệu', 15, THEME['muted'], align='center').draw(surface)
            return
        cols = list(self.df.columns)
        cw = (self.rect.w - 12) / max(1, len(cols))
        hdr = pygame.Rect(self.rect.x + 1, self.rect.y + 1, self.rect.w - 2, self.row_h)
        draw_rect(surface, hdr, THEME['header'], radius=6)
        for j, c in enumerate(cols):
            TextLabel((self.rect.x + 8 + j * cw, hdr.y, cw - 8, self.row_h), str(c), 13, THEME['text'], True).draw(surface)
        body = pygame.Rect(self.rect.x + 1, self.rect.y + self.row_h, self.rect.w - 2, self.rect.h - self.row_h - 2)
        old_clip = surface.get_clip()
        surface.set_clip(body)
        start = max(0, self.scroll_y // self.row_h)
        end = min(len(self.df), start + body.h // self.row_h + 2)
        for i in range(start, end):
            ry = body.y + i * self.row_h - self.scroll_y
            rr = pygame.Rect(body.x + 2, ry, body.w - 4, self.row_h)
            if i % 2:
                pygame.draw.rect(surface, THEME['row_alt'], rr)
            row = self.df.iloc[i]
            for j, c in enumerate(cols):
                TextLabel((self.rect.x + 8 + j * cw, ry, cw - 8, self.row_h), self._fmt(row[c]), 13, THEME['text']).draw(surface)
        surface.set_clip(old_clip)


class ChartView:
    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.df = None
        self.x_col = None
        self.y_col = None
        self.group_col = None

    def set_data(self, df, x_col, y_col, group_col=None):
        self.df, self.x_col, self.y_col, self.group_col = df, x_col, y_col, group_col

    def draw(self, surface):
        draw_rect(surface, self.rect, THEME['panel'], radius=8, border=1, border_color=THEME['border'])
        if self.df is None or self.df.empty or not self.y_col or self.y_col not in self.df.columns:
            TextLabel(self.rect, 'Không có biểu đồ', 14, THEME['muted'], align='center').draw(surface)
            return
        plot = self.rect.inflate(-64, -52).move(14, 4)
        pygame.draw.line(surface, THEME['border'], (plot.x, plot.bottom), (plot.right, plot.bottom), 1)
        pygame.draw.line(surface, THEME['border'], (plot.x, plot.y), (plot.x, plot.bottom), 1)
        vals = [float(v) for v in self.df[self.y_col].fillna(0)]
        vmax = max(vals) if vals else 1.0
        vmax = vmax if vmax > 0 else 1.0
        TextLabel((self.rect.x + 6, plot.y - 4, 54, 18), f'{vmax:.3g}', 11, THEME['muted'], align='right').draw(surface)
        TextLabel((self.rect.x + 6, plot.bottom - 10, 54, 18), '0', 11, THEME['muted'], align='right').draw(surface)
        TextLabel((plot.x, self.rect.y + 6, plot.w, 18), f'{self.y_col} theo {self.x_col or "index"}', 13, THEME['text'], True, 'center').draw(surface)
        palette = [THEME['accent'], THEME['ok'], THEME['warn'], THEME['danger'], (182, 132, 255)]
        if self.group_col and self.group_col in self.df.columns and self.x_col and self.x_col in self.df.columns:
            xs = list(dict.fromkeys(self.df[self.x_col].tolist()))
            groups = list(dict.fromkeys(self.df[self.group_col].tolist()))
            for gi, g in enumerate(groups):
                sub = self.df[self.df[self.group_col] == g]
                pts = []
                for _, r in sub.iterrows():
                    xi = xs.index(r[self.x_col])
                    px = plot.x + int((xi + 0.5) / max(1, len(xs)) * plot.w)
                    py = plot.bottom - int(float(r[self.y_col]) / vmax * plot.h)
                    pts.append((px, py))
                col = palette[gi % len(palette)]
                if len(pts) >= 2:
                    pygame.draw.lines(surface, col, False, pts, 2)
                for p in pts:
                    pygame.draw.circle(surface, col, p, 4)
                TextLabel((plot.x + gi * 130, self.rect.bottom - 20, 125, 16), str(g), 11, col).draw(surface)
            for xi, xv in enumerate(xs):
                if len(xs) <= 12 or xi % max(1, len(xs) // 8) == 0:
                    px = plot.x + int((xi + 0.5) / max(1, len(xs)) * plot.w)
                    TextLabel((px - 22, plot.bottom + 2, 44, 16), str(xv), 11, THEME['muted'], align='center').draw(surface)
        else:
            n = len(vals)
            bw = max(4, int(plot.w / max(1, n) * 0.65))
            labels = self.df[self.x_col].tolist() if self.x_col and self.x_col in self.df.columns else list(range(n))
            for i, v in enumerate(vals):
                cx = plot.x + int((i + 0.5) / max(1, n) * plot.w)
                bh = int(v / vmax * plot.h)
                bar = pygame.Rect(cx - bw // 2, plot.bottom - bh, bw, bh)
                draw_rect(surface, bar, palette[i % len(palette)], radius=3)
                if n <= 16 or i % max(1, n // 10) == 0:
                    TextLabel((cx - 32, plot.bottom + 2, 64, 16), str(labels[i]), 11, THEME['muted'], align='center').draw(surface)


class Toast:
    def __init__(self):
        self.msg = ''
        self.timer = 0.0
        self.color = THEME['ok']

    def show(self, msg, duration=3.0, color=None):
        self.msg = msg
        self.timer = duration
        self.color = color or THEME['ok']

    def update(self, dt):
        if self.timer > 0:
            self.timer = max(0.0, self.timer - dt)

    def draw(self, surface):
        if self.timer <= 0 or not self.msg:
            return
        f = font(14, True)
        w = min(surface.get_width() - 40, f.size(self.msg)[0] + 36)
        r = pygame.Rect((surface.get_width() - w) // 2, surface.get_height() - 54, w, 38)
        draw_rect(surface, r, THEME['panel'], radius=8, border=2, border_color=self.color)
        TextLabel(r.inflate(-16, 0), self.msg, 14, THEME['text'], True, 'center').draw(surface)
