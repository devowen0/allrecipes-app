import pandas as pd
import csv
import re

# Load CSV as strings to preserve original formatting
df = pd.read_csv("all_recipes.csv", dtype=str)

# List of keywords/phrases to append to the previous line
KEYWORDS = [
    "softened", "finely chopped", "sliced", "minced", "divided", "diced",
    "fat trimmed", "chopped", "beaten", "uncooked", "cooked", "crushed",
    "trimmed", "room temperature", "melted", "drained well", "patted dry",
    "grated", "rinsed", "drained", "rinsed and drained", "and chopped",
    "cored and chopped", "cut into chunks", "halved and cut into 1/2-inch pieces",
    "unpeeled", "halved"
]

# Function to format ingredients
def format_ingredients(ingredients):
    if pd.isna(ingredients):
        return ingredients

    # Split by commas and strip spaces, replace multiple spaces with single space
    parts = [re.sub(r'\s+', ' ', part.strip()) for part in ingredients.split(",")]

    formatted_parts = []
    for part in parts:
        lower_part = part.lower()

        # Merge if starts with 'or' or is exactly a keyword in our list
        if formatted_parts:
            if lower_part.startswith("or"):
                formatted_parts[-1] = f"{formatted_parts[-1]}, {part}"
            elif lower_part in KEYWORDS:
                formatted_parts[-1] = f"{formatted_parts[-1]}, {part}"
            else:
                formatted_parts.append(f"• {part}")
        else:
            formatted_parts.append(f"• {part}")

    return "\r\n".join(formatted_parts)

# Apply formatting to 'ingredients' column if it exists
if "ingredients" in df.columns:
    df["ingredients"] = df["ingredients"].apply(format_ingredients)

# Prompt user to rename each column
new_column_names = {}
for col in df.columns:
    new_name = input(f"Current column name: '{col}'. Enter new name (or press Enter to keep): ")
    if new_name.strip():
        new_column_names[col] = new_name.strip()
    else:
        new_column_names[col] = col  # Keep original if empty

# Rename columns
df.rename(columns=new_column_names, inplace=True)

# Find the index of 'Ingredients' after renaming
ingredients_idx = df.columns.get_loc(new_column_names.get("ingredients", "ingredients"))

# Process and analyze numeric columns to the right of 'Ingredients'
for col in df.columns[ingredients_idx + 1:]:
    # Replace blanks, NA, NaN, etc. with "N/A"
    df[col] = df[col].apply(lambda x: "N/A" if (pd.isna(x) or str(x).strip().lower() in ["", "na", "nan"]) else x)

    non_numeric = []
    integers = []
    decimals = []
    
    for val in df[col]:
        if val == "N/A":
            continue
        try:
            float_val = float(val)
            if "." in str(val):  # check if originally written as decimal
                decimals.append(val)
            else:
                integers.append(val)
        except ValueError:
            non_numeric.append(val)

    print(f"\nColumn '{col}':")
    if non_numeric:
        print("  ❌ Non-numeric entries found:")
        print(f"     {non_numeric}")
    else:
        if integers and not decimals:
            print("  ✅ All values are integers.")
        elif decimals and not integers:
            print("  ✅ All values are decimals.")
        elif integers and decimals:
            print("  ⚠️ Mixed: contains both integers and decimals.")
            # Show up to 10 examples
            print(f"  Example integers: {integers[:10]}")
            print(f"  Example decimals: {decimals[:10]}")
            # Prompt user for conversion
            while True:
                choice = input("Do you want to convert all to integers (i) or decimals (d)? ").lower()
                if choice in ['i', 'd']:
                    if choice == 'i':
                        df[col] = df[col].apply(
                            lambda x: int(float(x)) if x != "N/A" else x
                        )
                    else:
                        df[col] = df[col].apply(
                            lambda x: float(x) if x != "N/A" else x
                        )
                    print(f"  ✅ Column '{col}' converted to {'integers' if choice == 'i' else 'decimals'}.")
                    break
                else:
                    print("  ⚠️ Invalid input. Please type 'i' for integers or 'd' for decimals'.")

# Save to CSV with proper quoting for newlines
df.to_csv("all_recipes_edited.csv", index=False, quoting=csv.QUOTE_ALL)

print("\n✅ all_recipes_edited.csv created successfully with:")
print("   • Formatted ingredients (extra spaces removed, keywords merged)")
print("   • Renamed columns")
print("   • N/A-filled numeric columns")
print("   • Converted numeric types where needed")
