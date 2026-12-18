"""Split a camera stream into isolated signs using a resting interval."""


class LiveSigns:
    def __init__(self):
        self.reset()

    def reset(self):
        self.frames = []
        self.start = None
        self.last_active = None
        self.previous = None
        self.waiting = False

    def update(self, hands, now):
        if self.previous is not None and now - self.previous > 0.8:
            self.reset()
        self.previous = now
        raised = any(hand[:, 1].min() < 0.72 for hand in hands)
        if raised:
            self.last_active = now
        if self.waiting:
            if not raised and now - self.last_active >= 0.4:
                self.waiting = False
            return None
        if raised and self.start is None:
            self.start = now
        if self.start is None:
            return None
        if raised:
            self.frames.append(hands)
        if now - self.last_active < 0.4 and now - self.start < 5:
            return None
        result = self.frames
        duration = self.last_active - self.start
        self.start = None
        self.frames = []
        self.waiting = now - self.last_active < 0.4
        if duration >= 0.35 and len(result) >= 5:
            return result
        return None
