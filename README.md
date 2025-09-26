# Allrecipes App

A PySide6-based GUI app that recommends recipes using Bayesian ratings and keyword boosting. This app allows people to browse recipes based off of data in all_recipes_edited.csv, which is a cleaned version of all_recipes.csv. The script csv1.py was used to clean all_recipes.csv, in order to make the data more consistent and readable. 

Essentially, allrecipes.py provides a strong UI for the data in all_recipes_edited.csv, along with recommending recipes to you based off of your usage data and other people's ratings of recipes. 

## Features

- Browse recipes from a CSV dataset (TidyTuesday) with weighted recommendations
- View detailed recipe information, including:
  - Ingredients
  - Nutrition facts
  - Prep, cook, and total time
  - Ratings and reviews
- Search recipes with autocomplete suggestions
- Save favorite recipes locally
- Fetch recipe images dynamically with fallback handling
- Collapsible headers and interactive UI elements

## Skills Demonstrated

- Python: object-oriented programming, data manipulation with pandas and numpy
- GUI Development: PySide6 layouts, widgets, and animations
- Web Scraping: requests + BeautifulSoup to fetch recipe images
- Data Science Concepts: Bayesian rating, probability weighting, keyword-based recommendation
- File Management & Logging: saving viewed/favorite recipes, managing fallback resources

## Installation

1. Clone the repository:

```bash
git clone https://github.com/devowen0/allrecipes-app.git
cd allrecipes-app

Create a virtual environment (recommended):

python3 -m venv venv
source venv/bin/activate  # macOS/Linux
venv\Scripts\activate     # Windows

Install dependencies:

pip install -r requirements.txt

Usage
python allrecipes.py
or
python3 allrecipes.py

Data from TidyTuesday:

Data Science Learning Community (2024). Tidy Tuesday: A weekly social data project. https://tidytues.day

@misc{tidytuesday, 
  title = {Tidy Tuesday: A weekly social data project}, 
  author = {Data Science Learning Community}, 
  url = {https://tidytues.day}, 
  year = {2024} 
}

## 2. **requirements.txt**

- This lists all the Python packages needed for your app.  
- File name: `requirements.txt`  
- Example for your project:

pandas
numpy
PySide6
requests
beautifulsoup4

- You can generate it automatically if you’ve installed everything in a virtual environment:

```bash
pip freeze > requirements.txt