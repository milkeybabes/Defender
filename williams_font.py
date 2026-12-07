"""Williams Defender character font extracted from original mess0.src CHRTBL/LETTR* data.

Source font: 8 pixel rows, proportional packed-column widths; character spacing
is one pixel per TEXT1 in mess0.src. This is a static translation only.
No ROMs or MAME frames required at runtime.
"""

GLYPHS = {
    ' ': (1, bytes.fromhex('0000000000000000')),
    '!': (1, bytes.fromhex('0101010101000100')),
    ',': (1, bytes.fromhex('0000000000010110')),
    '.': (1, bytes.fromhex('0000000000000100')),
    '0': (3, bytes.fromhex('010101010101010011000000000011001111111111111100')),
    '1': (3, bytes.fromhex('000001000000000001111000000000001111111111111100')),
    '2': (3, bytes.fromhex('010100000001010011000001100011001111111000001100')),
    '3': (3, bytes.fromhex('010000000000010011000011000011001111111111111100')),
    '4': (3, bytes.fromhex('000001010000000001100011000000001111111111111100')),
    '5': (3, bytes.fromhex('010101010000010011101011000011001100001101011100')),
    '6': (3, bytes.fromhex('010101010101010011101011101011001100001101011100')),
    '7': (3, bytes.fromhex('010000000001010011000001111010001111111000000000')),
    '8': (3, bytes.fromhex('010101000101010011101011101011001101011001011100')),
    '9': (3, bytes.fromhex('010101010000010011101011000011001101011101011100')),
    ':': (1, bytes.fromhex('0000010000010000')),
    '?': (3, bytes.fromhex('010100000000000011000001010001001111111000000000')),
    'A': (3, bytes.fromhex('010101010101010011000011000000001111111111111100')),
    'B': (3, bytes.fromhex('010101010101010011000011000011001111111111111100')),
    'C': (3, bytes.fromhex('010101010101010011101010101011001100000000001100')),
    'D': (3, bytes.fromhex('010101010101010011000000000011001011111111111000')),
    'E': (3, bytes.fromhex('010101010101010011101011101011001100001000001100')),
    'F': (3, bytes.fromhex('010101010101010011101011101010001100001000000000')),
    'G': (3, bytes.fromhex('010101010101010011101010101011001100001101011100')),
    'H': (3, bytes.fromhex('010101010101010010101011101010000101011101010100')),
    'I': (2, bytes.fromhex('01010101010101001010101010101000')),
    'J': (3, bytes.fromhex('000000000001010000000000000011001111111111111100')),
    'K': (3, bytes.fromhex('010101010101010000000111010000000110000000100100')),
    'L': (3, bytes.fromhex('010101010101010010101010101011000000000000001100')),
    'M': (4, bytes.fromhex('0101010101010100111010101010100011101010000000001111111111111100')),
    'N': (3, bytes.fromhex('010101010101010011101010101010001101010101010100')),
    'O': (3, bytes.fromhex('010101010101010011101010101011001101010101011100')),
    'P': (3, bytes.fromhex('010101010101010011101011101010001101011100000000')),
    'Q': (3, bytes.fromhex('010101010101010011101010101011001101010101111110')),
    'R': (3, bytes.fromhex('010101010101010011101011101010001101011110010100')),
    'S': (3, bytes.fromhex('010101010000010011101011000011001100001111111100')),
    'T': (3, bytes.fromhex('110000000000000011111111111111001100000000000000')),
    'U': (3, bytes.fromhex('010101010101010010101010101011000101010101011100')),
    'V': (3, bytes.fromhex('010101010100000000000000001001000101010101100000')),
    'W': (4, bytes.fromhex('0101010101010000101010101010010010101010101001001010101010100000')),
    'X': (3, bytes.fromhex('010100000001010000001001100000000101100010010100')),
    'Y': (3, bytes.fromhex('010100000000000000001001010101000101100000000000')),
    'Z': (3, bytes.fromhex('010000000101010011000110000011001110000000001100')),
}

def measure(message, spacing=1):
    """Original hardware proportional width in raster pixels."""
    return sum(GLYPHS.get(c, GLYPHS["?"])[0]*2+spacing for c in message.upper())-spacing if message else 0

def draw_text(frame, message, x, y, color=9, spacing=1):
    """Render original 6809 packed glyphs using source glyph dimensions."""
    for char in message.upper():
        columns, raw = GLYPHS.get(char, GLYPHS["?"])
        for col in range(columns):
            for row in range(8):
                byte = raw[col*8+row]
                if byte & 0xF0: frame.pixel(x+2*col,y+row,color)
                if byte & 0x0F: frame.pixel(x+2*col+1,y+row,color)
        x += columns*2+spacing
    return x

def draw_center(frame, message, y, color=9, center_x=156):
    return draw_text(frame,message,center_x-measure(message)//2,y,color)
