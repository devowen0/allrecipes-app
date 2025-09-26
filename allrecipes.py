import sys
import pandas as pd
import numpy as np
from datetime import datetime
from PySide6.QtWidgets import (
    QApplication, QLabel, QVBoxLayout, QWidget, QTextBrowser,
    QHBoxLayout, QSpacerItem, QSizePolicy, QLineEdit, QCompleter
)
from PySide6.QtCore import Qt, QBuffer, QByteArray, QStringListModel
from PySide6.QtGui import QGuiApplication, QPixmap

import requests
from bs4 import BeautifulSoup
from PySide6.QtCore import Signal, QThread, QTimer
import base64
import os, random, time
from PySide6.QtCore import QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtWidgets import QScrollArea, QFrame, QProgressBar
from PySide6.QtGui import QPainter, QColor, QLinearGradient
import re
import math
from collections import Counter

def show_progress_bar(duration=3000):
    """
    Shows the progress bar and hides it automatically after `duration` ms.
    """
    progress_bar.show()
    
    # Optional: reset in case it was already running
    progress_bar.setValue(0)

    # Use QTimer to hide after duration
    QTimer.singleShot(duration, lambda: progress_bar.hide())

class RecipeLoader(QThread):
    finished = Signal(dict, bytes)  # emit recipe data and image bytes when done

    def __init__(self, recipe_row):
        super().__init__()
        self.recipe_row = recipe_row

    def run(self):
        # Gather recipe data
        data = get_recipe_data(self.recipe_row)
        raw_image_bytes = fetch_recipe_image_bytes(data["url"])
        self.finished.emit(data, raw_image_bytes)

def go_home():
    # Remove all widgets from content_layout except the top_row (home + search bar)
    for i in reversed(range(content_layout.count())):
        item = content_layout.itemAt(i)
        if item.layout() == top_row:
            continue  # keep the top row
        widget = item.widget()
        if widget:
            content_layout.removeWidget(widget)
            widget.deleteLater()
        elif item.layout():
            layout = item.layout()
            while layout.count():
                child = layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
            content_layout.removeItem(layout)

    # Recreate the startup recipes
    weights = df["Probability"].values
    indices = np.random.choice(df.index, size=30, replace=False, p=weights/weights.sum())
    startup_recipes_new = df.loc[indices]

    # Title at top
    title_label = QLabel("Recommended for you:")
    title_label.setStyleSheet("color: black; font-size:18pt; font-weight:bold;")
    title_label.setAlignment(Qt.AlignLeft)
    content_layout.addWidget(title_label)

    # Show the recipes below
    show_recipes_list(startup_recipes_new, skip_first_labels=1)

# --- Clickable QLabel ---
class ClickableLabel(QLabel):
    clicked = Signal()
    
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

# --- Load CSV file ---
df = pd.read_csv("all_recipes_edited.csv")

# --- Extract data ---
def get_recipe_data(row):
    return {
        "name": row["Name"],
        "url": row["URL"],
        "author": row["Author"],
        "date_published": row["Date Published"],
        "ingredients": row["Ingredients"],
        "calories": row["Calories"],
        "fat": row["Fat"],
        "carbs": row["Carbs"],
        "protein": row["Protein"],
        "avg_rating": row["Average Rating"],
        "total_ratings": row["Total Ratings"],
        "reviews": row["Reviews"],
        "prep_time": row["Prep Time"],
        "cook_time": row["Cook Time"],
        "total_time": row["Total Time"],
        "servings": row["Servings"]
    }

# --- Format date ---
def format_date(date_str):
    try:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.strftime("%d %B, %Y")
    except Exception:
        return date_str

# --- Format numbers ---
def fmt_num(x, unit=None):
    try:
        val = float(x)
        if abs(val - round(val)) < 1e-6:
            s = str(int(round(val)))
        else:
            s = str(round(val, 1)).rstrip('0').rstrip('.')
        return f"{s}{unit}" if unit else s
    except Exception:
        return str(x)

# --- Log viewed recipe to file ---
def log_viewed_recipe(title, max_lines=200, file_path="v.txt"):
    """
    Append the recipe title to v.txt. If file exceeds max_lines, remove the oldest line.
    """
    try:
        # Read existing lines
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f.readlines()]
        else:
            lines = []

        # Append the new title
        lines.append(title)

        # Trim if too many
        if len(lines) > max_lines:
            lines = lines[-max_lines:]  # keep only last max_lines entries

        # Write back
        with open(file_path, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(line + "\n")
    except Exception as e:
        print(f"Error logging viewed recipe: {e}")

# --- Fetch recipe image (with 15s total timeout + fallback PNG) ---
def fetch_recipe_image_bytes(url):
    start_time = time.time()
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, timeout=8, headers=headers)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        for attr in ("data-src", "data-hi-res-src", "data-srcset", "srcset", "src"):
            if time.time() - start_time > 15:
                raise TimeoutError("Image fetch took too long.")
            img_tag = soup.find("img", {attr: True})
            if img_tag:
                val = img_tag.get(attr)
                if val:
                    if "srcset" in attr and "," in val:
                        candidates = [piece.strip() for piece in val.split(",") if piece.strip()]
                        chosen = candidates[-1].split()[0] if candidates else val.split()[0]
                    else:
                        chosen = val.split()[0]
                    try:
                        img_resp = requests.get(chosen, timeout=8, headers=headers)
                        img_resp.raise_for_status()
                        return img_resp.content
                    except:
                        pass

        # fallback: plain <img src="">
        img_tag = soup.find("img")
        if img_tag and img_tag.get("src") and (time.time() - start_time) <= 15:
            img_resp = requests.get(img_tag.get("src"), timeout=8, headers=headers)
            img_resp.raise_for_status()
            return img_resp.content
    except:
        pass

    # --- fallback to random PNG in script folder ---
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
    png_files = [f for f in os.listdir(folder) if f.lower().endswith(".png")]
    if png_files:
        fallback_file = os.path.join(folder, random.choice(png_files))
        with open(fallback_file, "rb") as f:
            return f.read()
    return None
    
# --- Compute Bayesian weighted rating ---
C = df["Average Rating"].mean()
m = 50
df["BayesianRating"] = df.apply(
    lambda row: (row["Total Ratings"] / (row["Total Ratings"] + m)) * row["Average Rating"] +
                (m / (row["Total Ratings"] + m)) * C,
    axis=1
)

# Compute base ProbabilityRating
df["ProbabilityRating"] = (df["BayesianRating"] - 2) ** 30
df = df[df["ProbabilityRating"].notna() & (df["ProbabilityRating"] > 0)]

exclude_words = {
    "the", "best", "on", "and", "s", "easy", "old", "fashioned",
    "in", "a", "quick", "with", "how", "to", "make", "of", "out",
    "me", "you", "your", "be", "as", "can", "get", "want", "all",
    "long", "this", "these", "ever"
}

# Load keywords from f.txt
with open("f.txt", "r", encoding="utf-8") as f:
    keyword_lines = [line.strip().lower() for line in f if line.strip()]
    
# --- Load recently viewed recipes from v.txt ---
v_file_path = "v.txt"
if os.path.exists(v_file_path):
    with open(v_file_path, "r", encoding="utf-8") as f:
        viewed_lines = [line.strip() for line in f if line.strip()]
else:
    viewed_lines = []
    
# Preprocess titles and build 2-word phrase frequency counter
titles = df["Name"].dropna().astype(str)
phrase_counter = Counter()
for title in titles:
    words = re.findall(r'\b\w+\b', title.lower())
    for i in range(len(words) - 1):
        phrase_counter[f"{words[i]} {words[i+1]}"] += 1

# Convert keywords into sets and phrases
keyword_sets = []
keyword_phrases = []

for line in keyword_lines:
    words = [w for w in re.findall(r'\b\w+\b', line) if w not in exclude_words]
    if len(words) >= 2:
        for i in range(len(words) - 1):
            phrase = f"{words[i]} {words[i+1]}"
            if phrase_counter[phrase] >= 10:
                keyword_phrases.append(phrase)
                words[i] = words[i+1] = None
    words_filtered = set(w for w in words if w)
    if words_filtered:
        keyword_sets.append(words_filtered)

# Function to boost probability based on keyword matches
def compute_boost(title):
    title_lower = title.lower()
    title_words = set(re.findall(r'\b\w+\b', title_lower)) - exclude_words
    match_count = 0

    # Phrase matches first (f.txt)
    for phrase in keyword_phrases:
        if phrase in title_lower:
            match_count += 1

    # Fallback to single-word sets if no phrase matched
    if match_count == 0:
        for kws in keyword_sets:
            if title_words & kws:
                match_count += 1

    # Compute f.txt boost
    boost_f = 1 if match_count == 0 else 3 * math.log(9 * match_count, 9)

    # Compute v.txt boost
    match_count2 = 0
    h_values = []
    title_lower_v = title.lower()

    # Collect all positions of this title in v.txt
    for idx, line in enumerate(viewed_lines):
        if line.lower() == title_lower_v:
            match_count2 += 1
            h_values.append(len(viewed_lines) - 1 - idx)  # distance from bottom

    if match_count2 > 0:
        # Option 1: Use the most recent match (closest to bottom)
        h = min(h_values)
        
        # Option 2: Use the oldest match
        # h = max(h_values)
        
        # Option 3: Average all matches
        # h = sum(h_values) / len(h_values)

        boost_v = (0.05 * match_count2) * math.log(250 - h, 250)
    else:
        boost_v = 0  # no boost

    # Final boost = f.txt boost * v.txt boost
    return boost_f + boost_v
    
# Apply boost to all recipes
for idx, row in df.iterrows():
    boost_factor = compute_boost(row["Name"])
    df.at[idx, "ProbabilityRating"] *= boost_factor
    
# Normalize to get final selection probability
total_probability_rating = df["ProbabilityRating"].sum()
df["Probability"] = df["ProbabilityRating"] / total_probability_rating * 100

# --- PySide6 Application ---
app = QApplication(sys.argv)
screen = QGuiApplication.primaryScreen().geometry()
window_width = int(screen.width() * 0.8)
window_height = int(window_width / 1.5)

window = QWidget()
window.setWindowTitle("allrecipes")
window.setGeometry(100, 100, window_width, window_height)

main_layout = QHBoxLayout()
left_spacer = QSpacerItem(int(window_width*0.05), 0, QSizePolicy.Fixed, QSizePolicy.Expanding)
right_spacer = QSpacerItem(int(window_width*0.05), 0, QSizePolicy.Fixed, QSizePolicy.Expanding)

white_box = QWidget()
white_box.setStyleSheet("background-color: white; border-radius: 10px;")
content_layout = QVBoxLayout(white_box)
content_layout.setContentsMargins(20,20,20,20)
content_layout.setSpacing(10)

top_line = QFrame(white_box)
top_line.setFixedHeight(4)
top_line.setStyleSheet("background-color: #E7AB46;")
top_line.setGeometry(0, 0, 0, 4)  # start with 0 width
top_line.hide()  # initially hidden

# --- Search bar ---
search_bar = QLineEdit()
search_bar.setPlaceholderText("Search recipes...")
search_bar.setAlignment(Qt.AlignCenter)
search_bar.setStyleSheet("""
    color: black;
    border: 2px solid black;
    border-radius: 15px;
    padding: 5px 10px;
    font-size: 14pt;
""")
search_bar.setFocusPolicy(Qt.ClickFocus)

completer_model = QStringListModel()
completer = QCompleter(completer_model)
completer.setFilterMode(Qt.MatchContains)
completer.setMaxVisibleItems(15)
search_bar.setCompleter(completer)

def update_completer(text):
    if not text.strip():
        completer_model.setStringList([])
        return
    filtered = df[df["Name"].str.contains(text, case=False, na=False)]
    top15 = filtered.sort_values(by="BayesianRating", ascending=False).head(15)
    completer_model.setStringList(top15["Name"].tolist())

search_bar.textChanged.connect(update_completer)

def animate_top_line():
    top_line.show()
    animation = QPropertyAnimation(top_line, b"geometry")
    animation.setDuration(3000)  # 3 seconds
    animation.setStartValue(QRect(0, 0, 0, 4))
    animation.setEndValue(QRect(0, 0, white_box.width(), 4))
    animation.setEasingCurve(QEasingCurve.Linear)

    def hide_line():
        top_line.hide()
        top_line.setGeometry(0, 0, 0, 4)

    animation.finished.connect(hide_line)
    animation.start()

# --- Load a recipe in full view ---
def load_recipe(recipe_row):
    # --- Clear previous recipe widgets except top_row ---
    while content_layout.count() > 1:
        item = content_layout.takeAt(1)
        widget = item.widget()
        if widget:
            widget.deleteLater()

    data = get_recipe_data(recipe_row)
    log_viewed_recipe(data["name"])
    formatted_date = format_date(data["date_published"])
    calories_disp = fmt_num(data["calories"])
    fat_disp = fmt_num(data["fat"], 'g')
    carbs_disp = fmt_num(data["carbs"], 'g')
    protein_disp = fmt_num(data["protein"], 'g')
    prep_disp = fmt_num(data["prep_time"], ' mins')
    cook_disp = fmt_num(data["cook_time"], ' mins')
    total_disp = fmt_num(data["total_time"], ' mins')
    servings_disp = fmt_num(data["servings"])

    raw_image_bytes = fetch_recipe_image_bytes(data["url"])

    # --- Header Widget (title, stars, ratings, heart, author, date) ---
    header_widget = QWidget()
    header_layout = QVBoxLayout(header_widget)
    header_layout.setContentsMargins(0, 0, 0, 0)
    header_layout.setSpacing(3)

    # Title
    title_label = QLabel(f'<a href="{data["url"]}"><h1 style="color:black;">{data["name"]}</h1></a>')
    title_label.setTextFormat(Qt.RichText)
    title_label.setTextInteractionFlags(Qt.TextBrowserInteraction)
    title_label.setOpenExternalLinks(True)
    title_label.setAlignment(Qt.AlignCenter)
    header_layout.addWidget(title_label)

    # Stars and avg rating
    star_bg = QWidget()
    star_layout = QHBoxLayout(star_bg)
    star_layout.setContentsMargins(5, 0, 5, 0)
    star_layout.setAlignment(Qt.AlignCenter)
    star_size = 20

    try:
        avg_rating = float(data.get("avg_rating", 0) or 0)
    except:
        avg_rating = 0.0
    full_stars = int(avg_rating)
    decimal = avg_rating - full_stars
    half_star = 0.3 <= decimal <= 0.7
    if decimal > 0.7: full_stars += 1

    for _ in range(full_stars):
        lbl = QLabel()
        lbl.setPixmap(QPixmap("images/full-star.svg").scaled(star_size, star_size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        lbl.setAlignment(Qt.AlignVCenter)
        star_layout.addWidget(lbl)
    if half_star:
        lbl = QLabel()
        lbl.setPixmap(QPixmap("images/half-star.svg").scaled(star_size, star_size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        lbl.setAlignment(Qt.AlignVCenter)
        star_layout.addWidget(lbl)

    avg_rating_lbl = QLabel(
        f"<span style='text-decoration: underline; text-decoration-color:#E7AB46; font-weight:bold; font-size:14pt; color:black;'>{avg_rating}</span>"
    )
    avg_rating_lbl.setAlignment(Qt.AlignVCenter)
    star_layout.addWidget(avg_rating_lbl)

    import re
    def _safe_int_str(val):
        if val is None: return ""
        try: return str(int(float(val)))
        except: m = re.search(r'(\d[\d,]*)', str(val)); return m.group(1).replace(',', '') if m else ""
    total_ratings_str = _safe_int_str(data.get("total_ratings", ""))
    reviews_str = _safe_int_str(data.get("reviews", ""))
    ratings_and_reviews_html = f"({total_ratings_str}) | {reviews_str} Reviews" if reviews_str else f"({total_ratings_str})"
    ratings_lbl = QLabel(f"<span style='color:grey; font-size:12pt;'>{ratings_and_reviews_html}</span>")
    ratings_lbl.setAlignment(Qt.AlignVCenter)
    star_layout.addWidget(ratings_lbl)
    header_layout.addWidget(star_bg)

    # Heart + Save
    heart_row = QWidget()
    heart_layout = QHBoxLayout(heart_row)
    heart_layout.setContentsMargins(0, 0, 0, 0)
    heart_layout.setSpacing(2)
    heart_layout.setAlignment(Qt.AlignCenter)

    heart_label = ClickableLabel()
    heart_pix_empty = QPixmap("images/empty-heart.svg").scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    # Load the pixmap
    heart_pix_full = QPixmap("images/full-heart.svg").scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    # Create a new transparent pixmap of the same size
    gradient_pix = QPixmap(heart_pix_full.size())
    gradient_pix.fill(Qt.transparent)

    # Create a linear gradient from left to right
    gradient = QLinearGradient(0, 0, heart_pix_full.width(), 0)
    gradient.setColorAt(0, QColor("#D83F5C"))   # left color
    gradient.setColorAt(1, QColor("#ea596e"))   # right color

    # Paint the gradient onto the shape of the heart
    painter = QPainter(gradient_pix)
    painter.setCompositionMode(QPainter.CompositionMode_Source)
    painter.drawPixmap(0, 0, heart_pix_full)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(gradient_pix.rect(), gradient)
    painter.end()

    # Use this tinted pixmap
    heart_pix_full = gradient_pix
    save_label = ClickableLabel("Save")
    save_label.setStyleSheet("color: black; font-size: 14pt; margin-left: 4px;")

    recipe_title = data["name"]
    file_path = "f.txt"
    try:
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                saved = [line.strip() for line in f.readlines()]
        else: saved = []
    except: saved = []

    heart_state = {"filled": recipe_title in saved}
    heart_label.setPixmap(heart_pix_full if heart_state["filled"] else heart_pix_empty)
    save_label.setText("Saved" if heart_state["filled"] else "Save")  # <- initial text

    def toggle_heart():
        heart_state["filled"] = not heart_state["filled"]
        heart_label.setPixmap(heart_pix_full if heart_state["filled"] else heart_pix_empty)
        save_label.setText("Saved" if heart_state["filled"] else "Save")  # <- update text dynamically
        try:
            if os.path.exists(file_path):
                with open(file_path, "r", encoding="utf-8") as f:
                    saved = [line.strip() for line in f.readlines()]
            else: saved = []
            if heart_state["filled"]:
                if recipe_title not in saved: saved.append(recipe_title)
            else:
                saved = [title for title in saved if title != recipe_title]
            with open(file_path, "w", encoding="utf-8") as f:
                for title in saved: f.write(title + "\n")
        except Exception as e:
            print(f"Error updating favorites file: {e}")

    heart_label.clicked.connect(toggle_heart)
    save_label.clicked.connect(toggle_heart)

    heart_layout.addWidget(heart_label)
    heart_layout.addWidget(save_label)
    header_layout.addWidget(heart_row)

    # Author & date
    author_label = QLabel(f"<span style='color:black; font-size:14pt;'>By: {data['author']}</span>")
    author_label.setAlignment(Qt.AlignCenter)
    header_layout.addWidget(author_label)
    date_label = QLabel(f"<i style='color:black;'>{formatted_date}</i>")
    date_label.setAlignment(Qt.AlignCenter)
    header_layout.addWidget(date_label)

    content_layout.addWidget(header_widget)

    # --- Recipe content (image, ingredients, nutrition) ---
    image_html = ""
    if raw_image_bytes:
        pix = QPixmap()
        pix.loadFromData(raw_image_bytes)
        target_width = int(window_width * 0.4)
        if not pix.isNull():
            scaled_pix = pix.scaled(target_width, window_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QBuffer.WriteOnly)
            scaled_pix.save(buf, "JPEG")
            buf.close()
            encoded = base64.b64encode(ba.data()).decode("utf-8")
            image_html = f"<div style='text-align:center; margin-bottom:15px;'><img src='data:image/jpeg;base64,{encoded}' style='width:95%; border-radius:10px;'></div>"

    ingredients_html = "<div style='font-size:14pt; color:black;'><div style='font-weight:bold; font-size:22pt; margin-bottom:8px;'>Ingredients</div>"
    for line in str(data.get("ingredients", "")).split('\n'):
        if line.strip():
            clean_line = line.strip()
            while clean_line and clean_line[0] in "-•*›→ ":
                clean_line = clean_line[1:].lstrip()
            if not clean_line: continue
            ingredients_html += f"<div style='margin-bottom:10px; line-height:1.4; color:black;'><span style='color:#E7AB46;'>•</span> {clean_line}</div>"
    ingredients_html += "</div>"

    nutrition_html = f"""
    <div style='text-align:left; margin-top:25px; color:black;'>
        <span style='font-size:22pt; font-weight:bold;'>Nutrition Facts</span>
        <span style='font-size:12pt;'>&nbsp;(per serving)</span>
    </div>
    <div style='display:inline-block; text-align:center; margin-top:10px;'>
    <table style='table-layout:fixed; border-collapse:separate; color:black;'>
      <tr>
        <td style='padding:8px 66px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{calories_disp}</div></td>
        <td style='padding:8px 66px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{fat_disp}</div></td>
        <td style='padding:8px 66px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{carbs_disp}</div></td>
        <td style='padding:8px 66px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{protein_disp}</div></td>
      </tr>
      <tr>
        <td style='padding:8px 50px; color:black;'>Calories</td>
        <td style='padding:8px 50px; color:black;'>Fat</td>
        <td style='padding:8px 50px; color:black;'>Carbs</td>
        <td style='padding:8px 50px; color:black;'>Protein</td>
      </tr>
    </table>
    </div>
    """

    nutrition_html2 = f"""
    <div style='text-align:left; margin-top:25px; color:black;'>
        <span style='font-size:22pt; font-weight:bold;'>Time & Servings</span>
    </div>
    <div style='display:inline-block; text-align:center; margin-top:10px;'>
    <table style='table-layout:fixed; border-collapse:separate; color:black;'>
      <tr>
        <td style='padding:8px 50px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{prep_disp}</div></td>
        <td style='padding:8px 50px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{cook_disp}</div></td>
        <td style='padding:8px 50px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{total_disp}</div></td>
        <td style='padding:8px 50px;'><div style='font-weight:bold; font-size:18pt; color:black;'>{servings_disp}</div></td>
      </tr>
      <tr>
        <td style='padding:8px 50px; color:black;'>Prep Time</td>
        <td style='padding:8px 50px; color:black;'>Cook Time</td>
        <td style='padding:8px 50px; color:black;'>Total Time</td>
        <td style='padding:8px 50px; color:black;'>Servings</td>
      </tr>
    </table>
    </div>
    """

    # --- QTextBrowser for recipe content ---
    browser = QTextBrowser()
    browser.setOpenExternalLinks(False)
    browser.setStyleSheet("background-color: transparent; border: none;")
    browser.setHtml(image_html + ingredients_html + nutrition_html + nutrition_html2)
    content_layout.addWidget(browser)

    # --- Collapsible header on scroll ---
    header_collapsed = {"state": False}
    collapse_threshold = 100  # scroll position at which the header collapses

    # Optional: smooth animation
    header_animation = QPropertyAnimation(header_widget, b"maximumHeight")
    header_animation.setDuration(150)

    def on_scroll(value):
        """
        Collapse the header when the scroll position exceeds `collapse_threshold`.
        Expand it when the scroll position goes back above the top.
        """
        if value > collapse_threshold and not header_collapsed["state"]:
            # Collapse
            header_animation.stop()
            header_animation.setStartValue(header_widget.height())
            header_animation.setEndValue(0)
            header_animation.start()
            header_collapsed["state"] = True
        elif value <= collapse_threshold and header_collapsed["state"]:
            # Expand
            header_animation.stop()
            header_animation.setStartValue(header_widget.height())
            header_animation.setEndValue(16777215)  # default maximum height
            header_animation.start()
            header_collapsed["state"] = False

    # Connect the scroll event
    browser.verticalScrollBar().valueChanged.connect(on_scroll)

def show_recipes_list(rows, include_title=False, skip_first_labels=1):
    # Clear previous recipe widgets, but skip the first `skip_first_labels` widgets
    for i in reversed(range(content_layout.count())):
        if i < skip_first_labels:
            continue  # preserve first labels
        item = content_layout.itemAt(i)
        widget = item.widget()
        if widget and not isinstance(widget, QLineEdit):
            content_layout.removeWidget(widget)
            widget.deleteLater()
        elif item.layout():
            layout = item.layout()
            if layout != search_layout:
                while layout.count():
                    child = layout.takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
                content_layout.removeItem(layout)

    if include_title:
        title_label = QLabel("Recommended for you:")
        title_label.setStyleSheet("color: #E7AB46; font-size:24pt; font-weight:bold;")
        title_label.setAlignment(Qt.AlignLeft)
        content_layout.addWidget(title_label)

    results_browser = QTextBrowser()
    results_browser.setOpenExternalLinks(False)
    results_browser.setStyleSheet("background-color: white; border: none;")
    
    html = ""
    for idx, row in rows.iterrows():
        data = get_recipe_data(row)
        avg_rating = float(data["avg_rating"])
        full_stars = int(avg_rating)
        decimal = avg_rating - full_stars
        half_star = 0.3 <= decimal <= 0.7
        if decimal > 0.7: full_stars += 1
        stars_html = ''.join('<img src="images/full-star.svg" width="20" height="20">' for _ in range(full_stars))
        if half_star: stars_html += '<img src="images/half-star.svg" width="20" height="20">'
        html += f"""
        <div style="margin-bottom:20px; padding:10px; border-bottom:1px solid #ccc; color:black;">
            <a href='{idx}' style='text-decoration:none; color:#b22222;'><h2>{data['name']}</h2></a>
            <div style="display:flex; align-items:center; gap:5px; margin-bottom:5px; color:black;">
                {stars_html}
                <span style="font-weight:bold; text-decoration: underline; text-decoration-color:#E7AB46; color:black;">{avg_rating}</span>
                <span style="color:black;">({int(data['total_ratings'])})</span>
            </div>
            <div style="color:black; font-size:12pt;">By: {data['author']}</div>
        </div>
        """
    results_browser.setHtml(html)
    results_browser.anchorClicked.connect(
        lambda url: (
            load_recipe(df.loc[int(url.toString())]),
            # Add SVG icon next to the clicked link
            results_browser.insertHtml(
                f"<img src='loading-svgrepo-com2.svg' width='20' height='20' style='vertical-align:middle; margin-left:5px;'>"
            )
        )
    )
    content_layout.addWidget(results_browser)

# --- Search bar enter ---
def show_top15_results():
    text = search_bar.text().strip()
    if not text: return
    filtered = df[df["Name"].str.contains(text, case=False, na=False)]
    top15 = filtered.sort_values(by="BayesianRating", ascending=False).head(15)
    show_recipes_list(top15)

search_bar.returnPressed.connect(show_top15_results)

# --- Layout search bar ---
search_layout = QHBoxLayout()
search_layout.addStretch()
search_layout.addWidget(search_bar)
search_layout.addStretch()
content_layout.addLayout(search_layout)

# --- Startup: 30 weighted random recipes with title ---
weights = df["Probability"].values
indices = np.random.choice(df.index, size=30, replace=False, p=weights/weights.sum())
startup_recipes = df.loc[indices]

# Add title at the top-left
title_label = QLabel("Recommended for you:")
title_label.setStyleSheet("color: black; font-size:18pt; font-weight:bold;")
title_label.setAlignment(Qt.AlignLeft)
content_layout.addWidget(title_label)

# Show startup recipes below the title
show_recipes_list(startup_recipes, skip_first_labels=2)  # <-- new param

main_vlayout = QVBoxLayout()
main_vlayout.setContentsMargins(10, 10, 10, 10)  # small margins

# --- Top row with home icon + search bar ---
top_row = QHBoxLayout()
top_row.setContentsMargins(0, 0, 0, 0)
top_row.setSpacing(10)

# Home icon
home_label = ClickableLabel()
home_pix = QPixmap("images/home.svg").scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation)
home_label.setPixmap(home_pix)
home_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
home_label.clicked.connect(go_home)
top_row.addWidget(home_label)

# Spacer to push search bar to center
top_row.addStretch()

# Search bar
search_bar.setMaximumWidth(400)
top_row.addWidget(search_bar)

# Spacer on right to balance the layout
top_row.addStretch()

# Insert top_row at the top of the white box
content_layout.insertLayout(0, top_row)

# --- Progress bar below search bar ---
progress_bar = QProgressBar()
progress_bar.setRange(0, 0)  # Indeterminate progress
progress_bar.setTextVisible(False)
progress_bar.setFixedHeight(6)
progress_bar.setStyleSheet("""
    QProgressBar {
        border: 0px;
        background-color: #e0e0e0;
        border-radius: 3px;
    }
    QProgressBar::chunk {
        background-color: #E7AB46;
        border-radius: 3px;
    }
""")
progress_bar.hide()  # hide initially
content_layout.insertWidget(1, progress_bar)  # below top_row

scroll_area = QScrollArea()
scroll_area.setWidgetResizable(True)
scroll_area.setStyleSheet("background: transparent; border: none;")
scroll_area.setWidget(white_box)
main_vlayout.addWidget(scroll_area)

# --- Assemble layouts ---
main_layout.addSpacerItem(left_spacer)
main_layout.addLayout(main_vlayout)  # <-- use the vertical layout with the home icon
main_layout.addSpacerItem(right_spacer)
window.setLayout(main_layout)
window.show()
sys.exit(app.exec())
