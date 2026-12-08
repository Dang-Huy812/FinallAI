from textwrap import wrap
import pygame
from common.art import sprite
from common.screen import Screen, ScreenManager
from common.ui import THEME, TextLabel, draw_rect
from kakuro.screen import KakuroScreen
from nqueens.screen import NQueensScreen
from tank.screen import TankScreen


class MenuScreen(Screen):
    CARDS = [
        ('nqueens', 'N-Queens', 'SAT (Glucose3) & Min-Conflicts', 'Mô phỏng bàn cờ N×N, so sánh tốc độ SAT vs Local Search.', (88, 154, 255)),
        ('tank', 'Tank Battle', 'Minimax & Alpha-Beta Pruning', 'Đấu trường đối kháng 2 người/AI, hỗ trợ nạp agent ngoài.', (72, 199, 142)),
        ('kakuro', 'Kakuro', 'CSP & Constraint Propagation', 'Backtracking + MRV, Degree, LCV, Forward Checking & MAC.', (245, 184, 65)),
    ]

    def __init__(self, manager):
        self.manager = manager
        self.hovered = -1
        self.rects = [pygame.Rect(74 + i * 392, 230, 348, 360) for i in range(3)]

    def handle(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = next((i for i, r in enumerate(self.rects) if r.collidepoint(event.pos)), -1)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos):
                    self.manager.go(self.CARDS[i][0])
                    return

    def update(self, dt):
        pass

    def draw(self, surface):
        surface.fill(THEME['bg'])
        TextLabel((40, 68, 1200, 48), 'ĐỒ ÁN TRÍ TUỆ NHÂN TẠO', 34, THEME['text'], True, 'center').draw(surface)
        TextLabel((40, 122, 1200, 28), 'Chọn một trò chơi để mô phỏng và xem số liệu thực nghiệm', 16, THEME['muted'], align='center').draw(surface)
        for i, (key, title, sub, desc, accent) in enumerate(self.CARDS):
            r = self.rects[i]
            hov = i == self.hovered
            draw_rect(surface, r, THEME['card_hover'] if hov else THEME['card'], radius=14, border=2 if hov else 1, border_color=accent if hov else THEME['border'])
            draw_rect(surface, pygame.Rect(r.x + 24, r.y + 24, 64, 8), accent, radius=4)
            surface.blit(sprite(('queen', 'tank', 'grid')[i], 84), (r.right - 108, r.y + 24))
            TextLabel((r.x + 24, r.y + 56, r.w - 48, 40), title, 28, THEME['text'], True).draw(surface)
            TextLabel((r.x + 24, r.y + 106, r.w - 48, 28), sub, 15, accent, True).draw(surface)
            for j, line in enumerate(wrap(desc, 40)):
                TextLabel((r.x + 24, r.y + 160 + j * 26, r.w - 48, 28), line, 14, THEME['muted']).draw(surface)
            btn = pygame.Rect(r.x + 24, r.bottom - 72, r.w - 48, 44)
            draw_rect(surface, btn, accent if hov else THEME['panel'], radius=8, border=1, border_color=accent)
            TextLabel(btn, 'Mở trò chơi →', 15, (255, 255, 255) if hov else THEME['text'], True, 'center').draw(surface)
        TextLabel((40, 680, 1200, 28), 'Nhấn ESC trong màn hình trò chơi để mở menu tạm dừng', 13, THEME['muted'], align='center').draw(surface)


def main():
    pygame.init()
    screen = pygame.display.set_mode((1280, 760))
    pygame.display.set_caption('AI Final Project — N-Queens | Tank Battle | Kakuro')
    clock = pygame.time.Clock()
    mgr = ScreenManager()
    mgr.register('menu', MenuScreen(mgr))
    mgr.register('nqueens', NQueensScreen(mgr))
    mgr.register('tank', TankScreen(mgr))
    mgr.register('kakuro', KakuroScreen(mgr))
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                mgr.handle(event)
        mgr.update(dt)
        mgr.draw(screen)
        pygame.display.flip()
    pygame.quit()


if __name__ == '__main__':
    main()
