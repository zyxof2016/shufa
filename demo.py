"""
Full workflow demo:
  Synthetic rubbing -> Extract characters -> Generate copybooks with presets

Run: python demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from shufa import (
    ImagePreprocessor,
    CharacterExtractor,
    CharacterDatabase,
    CopybookGenerator,
    CHARACTERS_DIR,
    COPYBOOKS_DIR,
    SOURCE_IMAGES_DIR,
)
from shufa.data_source import SyntheticRubbingGenerator


def main():
    print("=" * 60)
    print("Shufa - Full Workflow Demo")
    print("=" * 60)
    print()

    # --------------------------------------------------
    # Step 1: Generate synthetic rubbing image
    # --------------------------------------------------
    print("[1/5] Generating synthetic rubbing image...")
    gen = SyntheticRubbingGenerator()
    rubbing_path = SOURCE_IMAGES_DIR / "test_rubbing.png"
    gen.create_grid_rubbing(rows=4, cols=5, char_size=120,
                            output_path=str(rubbing_path))
    print(f"      -> {rubbing_path}")

    # --------------------------------------------------
    # Step 2: Extract characters from rubbing
    # --------------------------------------------------
    print("[2/5] Extracting characters from rubbing...")
    extractor = CharacterExtractor()
    extract_dir = CHARACTERS_DIR / "rubbing_extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)

    # Use grid method since we know it's 4 rows x 5 cols
    characters = extractor.extract_all_characters(
        str(rubbing_path),
        method="grid",
        grid_rows=4,
        grid_cols=5,
        output_dir=str(extract_dir),
        is_rubbing=True
    )
    char_paths = [str(extract_dir / f"{k}.png") for k in sorted(characters.keys())]
    print(f"      -> Extracted {len(characters)} characters to {extract_dir}")

    # --------------------------------------------------
    # Step 3: Also generate standalone character images
    # --------------------------------------------------
    print("[3/5] Generating standalone character images...")
    synth_paths = gen.create_single_char_images(
        count=20, size=256,
        output_dir=str(CHARACTERS_DIR / "synthetic")
    )
    print(f"      -> Generated {len(synth_paths)} images")

    # --------------------------------------------------
    # Step 4: Generate copybooks with different presets
    # --------------------------------------------------
    print("[4/5] Generating copybooks with different presets...")
    output_dir = COPYBOOKS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    all_paths = char_paths + synth_paths

    presets = [
        ("beginner", "Beginner - Large grid, high opacity"),
        ("intermediate", "Intermediate - Medium grid, mi-zi-ge"),
        ("advanced", "Advanced - Small grid, low opacity"),
    ]

    for preset_name, desc in presets:
        generator = CopybookGenerator(preset=preset_name)
        out_path = output_dir / f"demo_{preset_name}.pdf"

        # Repeat each char 3 times for practice
        repeated = []
        for p in all_paths:
            repeated.extend([p] * 3)

        generator.generate_from_images(
            image_paths=repeated,
            output_path=str(out_path),
            title=f"Shufa Demo - {desc}",
            mode="trace"
        )
        print(f"      -> {out_path.name} ({preset_name})")

    # Also generate a copy mode copybook
    generator = CopybookGenerator(
        preset="intermediate",
        settings={"grid_type": "mi"}
    )
    out_copy = output_dir / "demo_copy_mode.pdf"
    generator.generate_from_images(
        image_paths=repeated[:40],
        output_path=str(out_copy),
        title="Shufa Demo - Copy Mode (Mi-zi-ge)",
        mode="copy"
    )
    print(f"      -> {out_copy.name} (copy mode)")

    # --------------------------------------------------
    # Step 5: Database stats
    # --------------------------------------------------
    print("[5/5] Database stats:")
    db = CharacterDatabase()
    db.init_default_styles()
    for s in db.get_all_styles():
        print(f"      - {s['id']}: {s['name']} ({s['author']})")

    print()
    print("=" * 60)
    print("Demo Complete!")
    print()
    print("Generated files in data/copybooks/:")
    for f in sorted(output_dir.glob("demo_*.pdf")):
        size_kb = f.stat().st_size / 1024
        print(f"  - {f.name}  ({size_kb:.0f} KB)")
    print()
    print("CLI examples:")
    print("  python main.py generate 'text' --preset beginner")
    print("  python main.py generate 'text' --grid-size 100 --cols 4 --opacity 0.3")
    print("  python main.py batch data/source_images -s ou_ti")
    print("=" * 60)


if __name__ == "__main__":
    main()
"""
Demo: Generate a test copybook with sample character images

Run: python demo.py
"""
import sys
import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from shufa import (
    ImagePreprocessor,
    CharacterExtractor,
    CharacterDatabase,
    CopybookGenerator,
    CHARACTERS_DIR,
    COPYBOOKS_DIR,
)


def create_test_characters():
    """
    Create test character images (simulating extracted calligraphy characters)
    Uses ASCII-only filenames to avoid Windows encoding issues
    """
    import cv2
    
    output_dir = CHARACTERS_DIR / "test_chars"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Use numbers for filenames (avoid Chinese encoding issues)
    char_names = ["yong", "he", "jiu", "nian", "sui", "zai", "gui", "chou", "mu", "chun"]
    paths = []
    
    for i, name in enumerate(char_names):
        # Create 256x256 white background with black strokes
        img = np.ones((256, 256), dtype=np.uint8) * 255
        
        # Draw some simulated brush strokes
        # Horizontal stroke
        cv2.line(img, (60, 100), (196, 100), 0, 8)
        # Vertical stroke
        cv2.line(img, (128, 60), (128, 196), 0, 8)
        # Left-falling stroke (pie)
        cv2.line(img, (128, 100), (80, 180), 0, 6)
        # Right-falling stroke (na)
        cv2.line(img, (128, 100), (176, 180), 0, 6)
        # Dot
        cv2.circle(img, (100, 70), 5, 0, -1)
        
        # Add slight variation for each character
        offset = i * 3
        cv2.line(img, (70 + offset, 130), (186 + offset, 130), 0, 4)
        
        # Add slight noise to simulate paper texture
        noise = np.random.randint(240, 255, img.shape, dtype=np.uint8)
        mask = img < 128
        img = np.where(mask, img, noise)
        
        # Save with ASCII-only filename
        path = output_dir / f"char_{i:02d}.png"
        cv2.imwrite(str(path), img)
        paths.append(str(path))
    
    print(f"[1/3] Created {len(paths)} test character images")
    print(f"      Directory: {output_dir}")
    
    return paths


def demo_generate_copybook(image_paths):
    """Generate test copybooks"""
    generator = CopybookGenerator()
    output_dir = COPYBOOKS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Repeat each character 4 times (simulating tracing practice)
    repeated_paths = []
    for path in image_paths:
        repeated_paths.extend([path] * 4)
    
    # Generate trace mode copybook (tian zi ge / grid)
    output_path = output_dir / "test_copybook_trace.pdf"
    generator.generate_from_images(
        image_paths=repeated_paths,
        output_path=str(output_path),
        title="Test Copybook - Trace Mode",
        grid_type="tian",
        mode="trace"
    )
    print(f"[2/3] Trace copybook: {output_path}")
    print(f"      Total cells: {len(repeated_paths)}")
    
    # Generate copy mode (mi zi ge / cross grid)
    output_path2 = output_dir / "test_copybook_copy.pdf"
    generator.generate_from_images(
        image_paths=repeated_paths,
        output_path=str(output_path2),
        title="Test Copybook - Copy Mode",
        grid_type="mi",
        mode="copy"
    )
    print(f"      Copy copybook: {output_path2}")
    
    # Generate blank practice sheet
    output_path3 = output_dir / "test_copybook_blank.pdf"
    generator.generate_from_images(
        image_paths=repeated_paths[:20],  # Fewer for blank
        output_path=str(output_path3),
        title="Test Copybook - Blank Practice",
        grid_type="tian",
        mode="blank"
    )
    print(f"      Blank copybook: {output_path3}")


def demo_database():
    """Show database capabilities"""
    db = CharacterDatabase()
    db.init_default_styles()
    
    styles = db.get_all_styles()
    print(f"\n[3/3] Database: {len(styles)} calligraphy styles")
    for s in styles:
        print(f"      - {s['id']}: {s['name']} ({s['author']}, {s['era']})")


def main():
    print("=" * 60)
    print("Calligraphy Copybook Generator - Demo")
    print("=" * 60)
    print()
    
    # 1. Create test character images
    image_paths = create_test_characters()
    
    # 2. Generate copybooks
    demo_generate_copybook(image_paths)
    
    # 3. Database features
    demo_database()
    
    print()
    print("=" * 60)
    print("Demo Complete!")
    print()
    print("Generated files:")
    print(f"  - data/copybooks/test_copybook_trace.pdf  (trace mode)")
    print(f"  - data/copybooks/test_copybook_copy.pdf   (copy mode)")
    print(f"  - data/copybooks/test_copybook_blank.pdf  (blank practice)")
    print()
    print("Workflow with real stele images:")
    print("  1. Place rubbing in: data/source_images/")
    print("  2. Extract chars:    python main.py extract <image>")
    print("  3. Import to DB:     python main.py import <dir> ou_ti")
    print("  4. Generate PDF:     python main.py generate 'text' -s ou_ti")
    print("=" * 60)


if __name__ == "__main__":
    main()
