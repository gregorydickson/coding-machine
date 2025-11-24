"""Tests for frontmatter parsing module.

Tests YAML frontmatter extraction from markdown files.
"""
import pytest
from src.agent.frontmatter import parse_frontmatter


class TestParseFrontmatter:
    """Test frontmatter parsing."""

    def test_parse_frontmatter_with_standard_delimiters(self):
        """Test parsing frontmatter with --- delimiters at start."""
        content = """---
id: test-workplan
title: Test Workplan
version: 1.0
---
# Main Content
This is the body.
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["id"] == "test-workplan"
        assert metadata["title"] == "Test Workplan"
        assert metadata["version"] == 1.0  # YAML parses as float
        assert "# Main Content" in remaining
        assert "This is the body." in remaining

    def test_parse_frontmatter_with_yaml_code_block(self):
        """Test parsing frontmatter in ```yaml code block."""
        content = """# Workplan
---
```yaml
id: test-workplan
title: Test Workplan
version: 1.0
```
---
# Tasks
- Task 1
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["id"] == "test-workplan"
        assert metadata["title"] == "Test Workplan"
        assert metadata["version"] == 1.0  # YAML parses as float
        assert "# Tasks" in remaining
        assert "- Task 1" in remaining

    def test_parse_frontmatter_no_frontmatter(self):
        """Test parsing content with no frontmatter."""
        content = """# Just a markdown file
No frontmatter here.
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata == {}
        assert remaining == content

    def test_parse_frontmatter_empty_string(self):
        """Test parsing empty string."""
        metadata, remaining = parse_frontmatter("")

        assert metadata == {}
        assert remaining == ""

    def test_parse_frontmatter_only_frontmatter(self):
        """Test parsing file with only frontmatter."""
        content = """---
id: test
title: Test
---
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["id"] == "test"
        assert metadata["title"] == "Test"
        assert remaining.strip() == ""

    def test_parse_frontmatter_nested_yaml(self):
        """Test parsing frontmatter with nested YAML structures."""
        content = """---
id: test
dependencies:
  - READY-01-foundation.md
  - READY-02-data.md
metadata:
  author: test
  tags:
    - python
    - testing
---
# Content
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["id"] == "test"
        assert len(metadata["dependencies"]) == 2
        assert metadata["dependencies"][0] == "READY-01-foundation.md"
        assert metadata["metadata"]["author"] == "test"
        assert metadata["metadata"]["tags"] == ["python", "testing"]

    def test_parse_frontmatter_invalid_yaml(self):
        """Test parsing frontmatter with invalid YAML."""
        content = """---
id: test
invalid: [unclosed bracket
---
# Content
"""
        with pytest.raises(ValueError) as exc_info:
            parse_frontmatter(content)

        assert "Invalid YAML" in str(exc_info.value) or "YAML" in str(exc_info.value)

    def test_parse_frontmatter_whitespace_handling(self):
        """Test parsing frontmatter with various whitespace."""
        content = """---
id:   test-with-spaces
title: "Test Title"
version:   1.0
---

# Content with blank line
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["id"] == "test-with-spaces"
        assert metadata["title"] == "Test Title"
        assert metadata["version"] == 1.0

    def test_parse_frontmatter_missing_closing_delimiter(self):
        """Test parsing frontmatter with missing closing delimiter."""
        content = """---
id: test
title: Test
"""
        # Should return empty dict when frontmatter is malformed (no closing ---)
        metadata, remaining = parse_frontmatter(content)
        assert metadata == {}

    def test_parse_frontmatter_yaml_types(self):
        """Test parsing frontmatter with various YAML types."""
        content = """---
string_field: test
int_field: 42
float_field: 3.14
bool_field: true
null_field: null
list_field:
  - item1
  - item2
---
# Content
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["string_field"] == "test"
        assert metadata["int_field"] == 42
        assert metadata["float_field"] == 3.14
        assert metadata["bool_field"] is True
        assert metadata["null_field"] is None
        assert metadata["list_field"] == ["item1", "item2"]

    def test_parse_frontmatter_multiline_strings(self):
        """Test parsing frontmatter with multiline strings."""
        content = """---
id: test
description: |
  This is a multiline
  description that spans
  multiple lines.
---
# Content
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata["id"] == "test"
        assert "multiline" in metadata["description"]
        assert "\n" in metadata["description"]

    def test_parse_frontmatter_preserves_content_order(self):
        """Test that content after frontmatter is preserved in order."""
        content = """---
id: test
---
# First Section
Content 1

# Second Section
Content 2
"""
        metadata, remaining = parse_frontmatter(content)

        assert "# First Section" in remaining
        assert "# Second Section" in remaining
        assert remaining.index("# First Section") < remaining.index("# Second Section")


class TestFrontmatterEdgeCases:
    """Test edge cases in frontmatter parsing."""

    def test_parse_frontmatter_yaml_block_without_outer_delimiters(self):
        """Test parsing YAML code block without outer --- delimiters."""
        content = """```yaml
id: test
title: Test
```
# Content
"""
        # This should not be parsed as frontmatter
        metadata, remaining = parse_frontmatter(content)
        assert metadata == {}

    def test_parse_frontmatter_with_multiple_yaml_blocks(self):
        """Test parsing with multiple YAML blocks (only first should be parsed)."""
        content = """---
```yaml
id: first
```
---

```yaml
id: second
```
"""
        metadata, remaining = parse_frontmatter(content)

        # Should parse the first YAML block (code block format)
        assert metadata.get("id") == "first"
        # Second yaml block should be in remaining content
        assert "id: second" in remaining

    def test_parse_frontmatter_empty_yaml(self):
        """Test parsing empty frontmatter."""
        content = """---
---
# Content
"""
        metadata, remaining = parse_frontmatter(content)

        assert metadata == {}
        assert "# Content" in remaining
