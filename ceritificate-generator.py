import csv
import os
import re
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# --- CONFIGURATION ---
# ==========================================
CSV_FILE = "AZGG RTDC 2026 Positions - Sheet1.csv"
TEMPLATE_1ST = "AZRTDC CERTIFICATE.png"
TEMPLATE_2ND = "AZRTDC CERTIFICATE-2.png"
TEMPLATE_3RD = "AZRTDC CERTIFICATE-3.png"

# --- FONT SETTINGS ---
# Point these to your specific font files (.ttf or .otf)
NAME_FONT_PATH = "EuphoriaScript-Regular.ttf"       # Font for the student's name
PREFIX_FONT_PATH = "Belleza-Regular.ttf"   # Font for the words "Of Class "
CLASS_FONT_PATH = "Baskerville.ttc"    # Font for the actual class (Bolded)

MAX_NAME_FONT_SIZE = 220
CLASS_FONT_SIZE = 120 
TEXT_COLOR = "black"

# --- POSITIONING ---
PADDING_FROM_LINE = 5 
# How many pixels BELOW the Name line should "Of Class [Class]" be written?
CLASS_Y_OFFSET_FROM_LINE = 120

OUTPUT_DIR = "Generated_Certificates"
# ==========================================

def convert_to_roman(class_name):
    """
    Finds any numbers in the class string and converts them to Roman numerals.
    Handles '1', '3-A', 'Senior-1', 'Senior-2', etc.
    """
    roman_map = {
        '1': 'I', '2': 'II', '3': 'III', '4': 'IV', '5': 'V',
        '6': 'VI', '7': 'VII', '8': 'VIII', '9': 'IX', '10': 'X'
    }
    
    def replace_match(match):
        num_str = match.group(0)
        return roman_map.get(num_str, num_str)
        
    class_str = str(class_name).strip()
    return re.sub(r'\d+', replace_match, class_str)

def find_certificate_line(image, start_y_ratio=0.35, end_y_ratio=0.70, start_x_ratio=0.15, end_x_ratio=0.85):
    """
    Scans to find the Y-coordinate of the main horizontal Name line.
    """
    gray = image.convert('L')
    width, height = gray.size
    pixels = gray.load()
    
    start_y = int(height * start_y_ratio)
    end_y = int(height * end_y_ratio)
    start_x = int(width * start_x_ratio)
    end_x = int(width * end_x_ratio)
    
    max_dark_pixels = 0
    detected_y = None
    
    for y in range(start_y, end_y):
        dark_count = 0
        for x in range(start_x, end_x):
            if pixels[x, y] < 120: 
                dark_count += 1
                
        if dark_count > max_dark_pixels:
            max_dark_pixels = dark_count
            detected_y = y
            
    if detected_y is None or max_dark_pixels < (width * 0.02):
        raise ValueError("Could not automatically detect the Name line in the image.")
        
    return detected_y

def draw_text_with_descenders(draw, text, x_pos, line_y_pos, font, max_text_width=None):
    """Draws text centered safely above a line, handling font scaling and descenders."""
    if max_text_width:
        font_size = font.size
        font_path = font.path
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        text_width = right - left
        
        while text_width > max_text_width and font_size > 10:
            font_size -= 1
            font = ImageFont.truetype(font_path, font_size)
            left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
            text_width = right - left

    left, top, right, bottom = draw.textbbox((x_pos, line_y_pos), text, font=font, anchor="ms")
    
    if bottom > line_y_pos:
        overflow = bottom - line_y_pos
        adjusted_y_pos = line_y_pos - overflow - PADDING_FROM_LINE
    else:
        adjusted_y_pos = line_y_pos - PADDING_FROM_LINE

    draw.text((x_pos, adjusted_y_pos), text, fill=TEXT_COLOR, font=font, anchor="ms")

def draw_certificate_data(image, student_name, class_name, name_line_y):
    """Draws the student name above the line, and 'Of Class [Class]' below the line."""
    draw = ImageDraw.Draw(image)
    image_width = image.width
    center_x = image_width / 2
    
    # ========================================
    # 1. DRAW STUDENT NAME (Above the line)
    # ========================================
    try:
        name_font = ImageFont.truetype(NAME_FONT_PATH, MAX_NAME_FONT_SIZE)
    except IOError:
        name_font = ImageFont.load_default()
        
    max_name_width = image_width * 0.8
    draw_text_with_descenders(draw, student_name, center_x, name_line_y, name_font, max_text_width=max_name_width)

    # ========================================
    # 2. DRAW "Of Class [Class]" (Below the line)
    # ========================================
    try:
        prefix_font = ImageFont.truetype(PREFIX_FONT_PATH, CLASS_FONT_SIZE)
        class_font = ImageFont.truetype(CLASS_FONT_PATH, CLASS_FONT_SIZE)
    except IOError:
        prefix_font = ImageFont.load_default()
        class_font = ImageFont.load_default()

    prefix_text = "Of Class "
    
    # Calculate widths to perfectly center the combined string
    prefix_width = draw.textlength(prefix_text, font=prefix_font)
    class_width = draw.textlength(class_name, font=class_font)
    total_width = prefix_width + class_width
    
    # Starting X coordinate to ensure the whole phrase is centered
    start_x = center_x - (total_width / 2)
    class_y_pos = name_line_y + CLASS_Y_OFFSET_FROM_LINE
    
    # Draw "Of Class " (using 'ls' anchor: left-aligned, baseline)
    draw.text((start_x, class_y_pos), prefix_text, fill=TEXT_COLOR, font=prefix_font, anchor="ls")
    
    # Draw the actual Class Name in the bold/alternate font
    class_text_x = start_x + prefix_width
    draw.text((class_text_x, class_y_pos), class_name, fill=TEXT_COLOR, font=class_font, anchor="ls")

    return image

def generate_certificates():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    templates = {
        '1st': TEMPLATE_1ST,
        '2nd': TEMPLATE_2ND,
        '3rd': TEMPLATE_3RD
    }

    template_line_y = {}
    class_counts = {}

    with open(CSV_FILE, mode='r', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        
        for row in reader:
            raw_class = row.get('Class', '').strip()
            if not raw_class:
                continue
                
            roman_class = convert_to_roman(raw_class)
            class_counts[roman_class] = class_counts.get(roman_class, 0) + 1
            class_index = class_counts[roman_class]
            
            file_prefix = f"Class_{roman_class}"
            if class_index > 1:
                file_prefix += f"_Instance{class_index}"

            for position in ['1st', '2nd', '3rd']:
                student_name = row.get(position, '').strip()
                
                if student_name:
                    template_path = templates[position]
                    try:
                        img = Image.open(template_path)
                        
                        # Detect the main name line only once per template type
                        if position not in template_line_y:
                            print(f"\nAnalyzing Layout for {position} position template...")
                            name_y = find_certificate_line(img)
                            template_line_y[position] = name_y
                            print(f" -> Name Line detected at Y: {int(name_y)}\n")
                            
                        name_line_y = template_line_y[position]
                        
                        # Apply all text and styling logic
                        img = draw_certificate_data(img, student_name, roman_class, name_line_y)
                        
                        output_filename = f"{file_prefix}_{position}.jpg"
                        output_path = os.path.join(OUTPUT_DIR, output_filename)
                        
                        img.save(output_path, "JPEG", quality=95)
                        print(f"Generated: {output_filename} (Name: {student_name}, Class: {roman_class})")
                        
                    except FileNotFoundError:
                        print(f"Error: Template for {position} ('{template_path}') not found.")
                    except ValueError as e:
                        print(f"Error processing {template_path}: {e}")

if __name__ == "__main__":
    generate_certificates()
    print("\nCertificate generation complete!")