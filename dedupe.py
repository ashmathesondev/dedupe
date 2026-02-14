import os
import hashlib
import argparse
from pathlib import Path
from tqdm import tqdm

# Supported media extensions based on user requirements
SUPPORTED_EXTENSIONS = {'.jpg', '.jpeg', '.cr3', '.png', '.mp4'}

def get_file_hash(file_path):
    """Compute the SHA-256 hash of a file."""
    sha256_hash = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            # Read and update hash string value in blocks of 4K
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        print(f"Error hashing {file_path}: {e}")
        return None

def scan_directory(target_path, deep=False):
    """
    Scans the given target_path for media files at the root and duplicates in subdirectories.
    Returns (root_files_count, duplicates)
    """
    target_path = Path(target_path).resolve()
    if not target_path.is_dir():
        raise ValueError(f"{target_path} is not a valid directory.")

    # 1. Scan root for media files
    # root_data[size] = list of dicts {'path': str, 'name': str, 'hash': str|None}
    root_data = {}
    total_root_files = 0
    
    # Get list of files in root for progress bar
    root_items = [item for item in target_path.iterdir() if item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS]
    
    if not root_items:
        return 0, []

    print(f"Scoping root directory (Deep mode: {'ON' if deep else 'OFF'})...")
    for item in tqdm(root_items, desc="Analyzing root files", unit=" file"):
        size = item.stat().st_size
        file_hash = get_file_hash(item) if deep else None
        
        if size not in root_data:
            root_data[size] = []
        
        root_data[size].append({
            'path': str(item),
            'name': item.name,
            'hash': file_hash
        })
        total_root_files += 1

    duplicates = [] # List of tuples (subdir_file, root_file)

    # 2. Recursively scan subdirectories
    print("Scanning subdirectories for duplicates...")
    
    with tqdm(desc="Processing subdirectories", unit=" file") as pbar:
        for root, dirs, files in os.walk(target_path):
            current_path = Path(root)
            
            # Skip the root directory itself
            if current_path == target_path:
                continue
                
            for file in files:
                file_path = current_path / file
                pbar.update(1)
                
                if file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                    try:
                        size = file_path.stat().st_size
                    except Exception:
                        continue
                    
                    # Optimization: Only look deeper if size matches something in root
                    if size in root_data:
                        file_hash = None # Lazy hash
                        
                        for candidate in root_data[size]:
                            is_dup = False
                            if deep:
                                if file_hash is None:
                                    file_hash = get_file_hash(file_path)
                                if file_hash and file_hash == candidate['hash']:
                                    is_dup = True
                            else:
                                # Fast mode: matching size AND filename
                                if file_path.name == candidate['name']:
                                    is_dup = True
                                    
                            if is_dup:
                                duplicates.append((str(file_path), candidate['path']))
                                # Once found a duplicate, we can potentially stop checking other root files 
                                # if we assume no duplicates exist AT THE ROOT itself.
                                break 
    
    return total_root_files, duplicates

def generate_report(target_dir, root_count, duplicates, log_file, deep, deleted_files=None):
    """Writes the deduplication report to a file."""
    try:
        with open(log_file, "w", encoding="utf-8") as f:
            f.write("Photo and Video Deduplication Report\n")
            f.write("=====================================\n")
            f.write(f"Target Directory: {os.path.abspath(target_dir)}\n")
            f.write(f"Comparison Mode: {'Deep (Content Hash)' if deep else 'Fast (Size + Filename)'}\n")
            f.write(f"Files found in root: {root_count}\n")
            f.write(f"Duplicates found in subdirectories: {len(duplicates)}\n")
            if deleted_files is not None:
                f.write(f"Files deleted from root: {len(deleted_files)}\n")
            f.write("\n")
            
            if duplicates:
                f.write("Duplicate Files Found:\n")
                f.write("----------------------\n")
                for dup, orig in duplicates:
                    status = " (DELETED FROM ROOT)" if deleted_files and orig in deleted_files else ""
                    f.write(f"Duplicate: {dup}\n")
                    f.write(f"Original in root: {orig}{status}\n")
                    f.write("-" * 20 + "\n")
            else:
                f.write("No duplicates found in subdirectories.\n")
        return True
    except Exception as e:
        print(f"Error writing to log file: {e}")
        return False

def find_duplicates(target_dir, log_file, deep, clean):
    try:
        if clean and not deep:
            print("Error: The -clean option can only be used in conjunction with -deep.")
            return

        print(f"Scanning directory: {target_dir}")
        root_count, duplicates = scan_directory(target_dir, deep=deep)
        
        if root_count == 0:
            print("No supported media files found in the root directory.")
            return

        print(f"Found {root_count} media files in root.")
        print(f"Found {len(duplicates)} duplicates in subdirectories.")
        
        # Collect info for the report/clean
        deleted_files = []
        if clean and duplicates:
            print("Cleaning duplicates from root...")
            # Use a set to avoid trying to delete the same root file multiple times
            root_files_to_delete = {orig for dup, orig in duplicates}
            for root_file in tqdm(root_files_to_delete, desc="Deleting root files", unit=" file"):
                try:
                    os.remove(root_file)
                    deleted_files.append(root_file)
                except Exception as e:
                    print(f"Error deleting {root_file}: {e}")

        if generate_report(target_dir, root_count, duplicates, log_file, deep, deleted_files):
            print(f"Report written to: {log_file}")
            if deleted_files:
                print(f"Successfully deleted {len(deleted_files)} root files.")
            
    except Exception as e:
        import traceback
        print(f"Error during scan: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find duplicates of root media files in subdirectories.")
    parser.add_argument("directory", help="The directory to scan.")
    parser.add_argument("--log", default="duplicates_report.txt", help="The report file name (default: duplicates_report.txt).")
    parser.add_argument("-deep", action="store_true", help="Enable deep comparison (hashes file contents).")
    parser.add_argument("-clean", action="store_true", help="Delete root files that have duplicates in subdirectories (requires -deep).")
    
    args = parser.parse_args()
    
    find_duplicates(args.directory, args.log, args.deep, args.clean)
