import os

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.utils import get_color_from_hex as rgb, platform

LANGS = [("fr", "FR"), ("es", "ES")]
INK = rgb("#14213d")


class Card(FloatLayout):
    """One full screen: flag background, the foreign text, then English."""
    
    def __init__(self, code, text, english, is_word, **kw):
        super().__init__(**kw)
        self.english = english
        self.code = code 
        self.top_text = Label(text=text, color=INK, bold=True, halign="center",
                              font_size=sp(44 if is_word else 28),
                              size_hint=(.76, None), pos_hint={"center_x": .5, "y": .5})
        self.low_text = Label(text=english, color=INK, halign="center", valign="top",
                              font_size=sp(22), size_hint=(.76, None),
                              pos_hint={"center_x": .5, "top": .47})
        for label in (self.top_text, self.low_text):
            label.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                       texture_size=lambda w, v: setattr(w, "height", v[1]))
            self.add_widget(label)
        self.bind(pos=self.paint, size=self.paint)
    
    def paint(self, *_):
        x, y, w, h = *self.pos, *self.size 
        self.canvas.before.clear()
        with self.canvas.before:
            if self.code == "fr":
                bands = [("#ffffff", x, y, w, h), ("#0055a4", x, y, w * .1, h),
                         ("#ef4135", x + w * .9, y, w * .1, h)]
            else:
                bands = [("#f1bf00", x, y, w, h), ("#aa151b", x, y, w, h * .2),
                         ("#aa151b", x, y + h * .8, w, h * .2)]
            for colour, bx, by, bw, bh in bands:
                Color(*rgb(colour))
                Rectangle(pos=(bx, by), size=(bw, bh))
                
                
class Root(FloatLayout):
    """Order: FR word, FR sentence, ES word, ES sentence, next pair."""
    
    def __init__(self, data, save_path, **kw):
        super().__init__(**kw)
        self.data, self.save_path = data, save_path
        self.total = 4 * min(len(data["fr"]), len(data["es"]))
        try:
            with open(save_path) as f:
                self.step = int(f.read()) % self.total 
        except (OSError, ValueError):
            self.step = 0
        self.tts = self.start_tts()
        self.card = self.make_card()
        self.add_widget(self.card)
        self.later = Clock.schedule_once(self.speak, 1.5)  # engine needs time to start
        
    def current(self):
        pair, slot = divmod(self.step, 4)
        code = LANGS[slot // 2][0]
        word, meaning, sentence, english = self.data[code][pair]
        is_word = slot % 2 == 0
        return (code, word, meaning, True) if is_word else (code, sentence, english, False)
        
    def make_card(self):
        return Card(*self.current(), size_hint=(1, 1))
        
    def move(self, direction):
        self.step = (self.step + direction) % self.total
        with open(self.save_path, "w") as f:
            f.write(str(self.step))
        old, new = self.card, self.make_card()
        new.pos_hint = {"x": 0, "y": -direction}
        self.add_widget(new)
        self.card = new
        Animation(pos_hint={"x": 0, "y": 0}, d=.22, t="out_cubic").start(new)
        leave = Animation(pos_hint={"x": 0, "y": direction}, d=.22, t="out_cubic")
        leave.bind(on_complete=lambda *_: self.remove_widget(old))
        leave.start(old)
        self.later.cancel()
        self.later = Clock.schedule_once(self.speak, .3)
        
    def on_touch_up(self, touch):
        dy = touch.y - touch.oy
        if len(self.children) > 1:  # still sliding
            return True
        if abs(dy) > dp(60):
            self.move(1 if dy > 0 else -1)
        elif abs(dy) < dp(30) and abs(touch.x - touch.ox) < dp(30):
            self.speak()
        return True
        
    def start_tts(self):
        if platform != "android":
            return None
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        try:
            return autoclass("android.speech.tts.TextToSpeech")(activity, None)
        except Exception as error:
            print("Text-to-speech failed to start:", error)
            return None
        
    def speak(self, *_):
        if not self.tts:
            self.card.low_text.text = self.card.english + "\n\n[No speech engine started]"
            return
        code, text = self.current()[:2]
        problem = ""
        try:
            from jnius import autoclass
            locale = autoclass("java.util.Locale")(code, dict(LANGS)[code])
            if self.tts.setLanguage(locale) < 0:
                problem = "Voice for this language is missing. Install it in the phone's text-to-speech settings."
            elif self.tts.speak(text, 0, None) != 0:
                problem = "Speech engine not ready. Tap again, or check text-to-speech settings."
        except Exception as error:
            problem = f"Speech error: {error}"
        label = self.card.low_text
        label.text = self.card.english + "\n\n" + (problem or "[Sent to speech engine]")


class LingoApp(App):
    def build(self):
        data = {}
        here = os.path.dirname(os.path.abspath(__file__))
        for code, _ in LANGS:
            with open(os.path.join(here, code + ".tsv"), encoding="utf-8") as f:
                data[code] = [line.rstrip("\n").split("\t") for line in f]
        return Root(data, os.path.join(self.user_data_dir, "place.txt"))
        
        
if __name__ == "__main__":
    LingoApp().run()
