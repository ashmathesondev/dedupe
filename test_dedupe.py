import pytest
import os
from pathlib import Path
from dedupe import get_file_hash, scan_directory

def test_get_file_hash(tmp_path):
    """Test that hashing works correctly for a known file content."""
    test_file = tmp_path / "test.jpg"
    content = b"test content"
    test_file.write_bytes(content)
    
    # Expected SHA-256 for "test content"
    import hashlib
    expected_hash = hashlib.sha256(content).hexdigest()
    
    assert get_file_hash(test_file) == expected_hash

def test_scan_directory_fast(tmp_path):
    """Test fast mode: matches by name and size."""
    # Root file
    img1 = tmp_path / "img1.jpg"
    img1.write_text("content")
    
    sub = tmp_path / "subdir"
    sub.mkdir()
    
    # Duplicate (same name, same size/content)
    dup = sub / "img1.jpg"
    dup.write_text("content")
    
    # Different name (not a duplicate in fast mode)
    diff_name = sub / "copy_img1.jpg"
    diff_name.write_text("content")
    
    root_count, duplicates = scan_directory(tmp_path, deep=False)
    
    assert root_count == 1
    assert len(duplicates) == 1
    assert str(dup) in [d[0] for d in duplicates]
    assert str(diff_name) not in [d[0] for d in duplicates]

def test_scan_directory_deep(tmp_path):
    """Test deep mode: matches by content regardless of name."""
    # Root file
    img1 = tmp_path / "img1.jpg"
    img1.write_text("unique content")
    
    sub = tmp_path / "subdir"
    sub.mkdir()
    
    # Duplicate (different name, same content)
    dup = sub / "completely_different_name.jpg"
    dup.write_text("unique content")
    
    # Not a duplicate (same name, different content)
    false_dup = sub / "img1.jpg"
    false_dup.write_text("other content")
    
    root_count, duplicates = scan_directory(tmp_path, deep=True)
    
    assert root_count == 1
    assert len(duplicates) == 1
    assert str(dup) in [d[0] for d in duplicates]
    assert str(false_dup) not in [d[0] for d in duplicates]

def test_scan_directory_no_media_in_root(tmp_path):
    """Test handling when no media files are in root."""
    sub1 = tmp_path / "subdir1"
    sub1.mkdir()
    img1 = sub1 / "img1.jpg"
    img1.write_text("content1")
    
    root_count, duplicates = scan_directory(tmp_path)
    
    assert root_count == 0
    assert duplicates == []

def test_find_duplicates_clean(tmp_path):
    """Test the find_duplicates function with the -clean option."""
    from dedupe import find_duplicates
    
    # Root file
    root_img = tmp_path / "root_img.jpg"
    root_img.write_text("duplicate content")
    
    sub = tmp_path / "sub"
    sub.mkdir()
    
    # Subdir duplicate
    sub_img = sub / "sub_img.jpg"
    sub_img.write_text("duplicate content")
    
    log_file = tmp_path / "report.txt"
    
    # Run with deep=True, clean=True
    find_duplicates(str(tmp_path), str(log_file), deep=True, clean=True)
    
    # Verify report existence
    assert log_file.exists()
    
    # Verify root file is deleted
    assert not root_img.exists()
    
    # Verify sub file still exists
    assert sub_img.exists()
    
    # Check report content for deletion status
    report_text = log_file.read_text()
    assert "Files deleted from root: 1" in report_text
    assert "(DELETED FROM ROOT)" in report_text

def test_find_duplicates_clean_no_deep(tmp_path):
    """Test that -clean without -deep does nothing and warns."""
    from dedupe import find_duplicates
    
    root_img = tmp_path / "root_img.jpg"
    root_img.write_text("content")
    
    sub = tmp_path / "sub"
    sub.mkdir()
    dup = sub / "root_img.jpg"
    dup.write_text("content")
    
    log_file = tmp_path / "report.txt"
    
    # Run with deep=False, clean=True
    find_duplicates(str(tmp_path), str(log_file), deep=False, clean=True)
    
    # Root file should NOT be deleted because deep was False
    assert root_img.exists()
    assert not log_file.exists() # find_duplicates returns early on error
