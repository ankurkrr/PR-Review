from app.utils.diff_mapper import get_valid_lines_from_patch, map_comment_to_valid_line

def test_get_valid_lines():
    patch = """@@ -1,5 +1,6 @@
 import os
+import sys
 def foo():
-    pass
+    print("bar")
     return True
"""
    # Assuming the current file starting state:
    # 1: import os
    # 2: import sys             <-- added
    # 3: def foo():
    # 4:    print("bar")        <-- modified
    # 5:    return True
    
    # We expect get_valid_lines_from_patch to return [2, 4]
    lines = get_valid_lines_from_patch(patch)
    assert 2 in lines
    assert 4 in lines
    assert 1 not in lines # unchanged
    assert 3 not in lines # unchanged

def test_map_comment_to_valid_line():
    valid_lines = [10, 11, 15, 20]
    
    assert map_comment_to_valid_line(15, valid_lines) == 15
    assert map_comment_to_valid_line(14, valid_lines) == 15
    assert map_comment_to_valid_line(13, valid_lines) == 11
    assert map_comment_to_valid_line(25, valid_lines) == 20
