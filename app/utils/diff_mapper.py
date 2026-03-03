def get_valid_lines_from_patch(patch: str) -> list[int]:
    """
    Parses a unified diff patch and returns a list of line numbers
    that were added or modified (the RIGHT side of the diff).
    """
    if not patch:
        return []

    valid_lines = []
    current_line = 0
    
    for line in patch.split('\n'):
        if line.startswith('@@'):
            # Example: @@ -10,5 +10,7 @@
            # Extract the new line start (e.g., +10,7)
            parts = line.split(' ')
            for part in parts:
                if part.startswith('+'):
                    coords = part[1:].split(',')
                    current_line = int(coords[0])
                    break
        elif line.startswith('+') and not line.startswith('+++'):
            valid_lines.append(current_line)
            current_line += 1
        elif line.startswith('-') and not line.startswith('---'):
            pass # Removed line, not present in RIGHT side
        else:
            current_line += 1
            
    return valid_lines

def map_comment_to_valid_line(comment_line: int, valid_lines: list[int]) -> int:
    """
    Ensures the comment is placed on a valid line within the patch.
    If the AI flags a line outside the patch, we map it to the closest valid line
    to ensure GitHub doesn't reject the review.
    """
    if not valid_lines:
        return comment_line

    if comment_line in valid_lines:
        return comment_line
        
    # Find the closest valid line
    closest_line = min(valid_lines, key=lambda x: abs(x - comment_line))
    return closest_line
