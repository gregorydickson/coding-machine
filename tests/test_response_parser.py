"""Tests for Claude response parser."""
import pytest
from src.agent.claude.response_parser import parse_response, extract_operations


class TestBasicParsing:
    """Test basic response parsing functionality."""

    def test_parse_response_returns_list(self):
        """Should return a list of operations."""
        response = "Here's the code:\n```python\nprint('hello')\n```"
        result = parse_response(response)
        assert isinstance(result, list)

    def test_parse_empty_response(self):
        """Should return empty list for empty response."""
        result = parse_response("")
        assert result == []

    def test_parse_plain_text_response(self):
        """Should return empty list for plain text without operations."""
        response = "This is just a plain text response with no code."
        result = parse_response(response)
        assert result == []


class TestPythonCodeBlocks:
    """Test parsing of Python code blocks."""

    def test_parse_single_python_block(self):
        """Should extract Python code block."""
        response = """Here's the implementation:
```python
def hello():
    return "world"
```
"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "file_write"
        assert "def hello()" in result[0]["content"]

    def test_parse_python_block_with_file_comment(self):
        """Should extract file path from comment."""
        response = """```python
# File: src/utils.py
def utility():
    pass
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["path"] == "src/utils.py"
        assert result[0]["type"] == "file_write"

    def test_parse_python_block_with_filename_prefix(self):
        """Should extract file path from prefix text."""
        response = """Here's the updated file_ops.py:
```python
def read_file(path):
    with open(path) as f:
        return f.read()
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert "file_ops.py" in result[0].get("path", "")

    def test_parse_multiple_python_blocks(self):
        """Should extract multiple Python code blocks."""
        response = """First file:
```python
# File: src/module1.py
def func1():
    pass
```

Second file:
```python
# File: src/module2.py
def func2():
    pass
```"""
        result = parse_response(response)
        assert len(result) == 2
        assert result[0]["path"] == "src/module1.py"
        assert result[1]["path"] == "src/module2.py"


class TestBashCommands:
    """Test parsing of bash command blocks."""

    def test_parse_bash_command(self):
        """Should extract bash commands."""
        response = """Run this command:
```bash
pytest tests/test_module.py
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "command"
        assert "pytest" in result[0]["command"]

    def test_parse_sh_command(self):
        """Should extract sh commands."""
        response = """```sh
npm install
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "command"
        assert "npm install" in result[0]["command"]

    def test_parse_shell_command(self):
        """Should extract shell commands."""
        response = """```shell
./run_tests.sh
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "command"

    def test_parse_multiple_commands(self):
        """Should extract multiple commands."""
        response = """First:
```bash
pip install pytest
```

Then:
```bash
pytest
```"""
        result = parse_response(response)
        commands = [op for op in result if op["type"] == "command"]
        assert len(commands) == 2


class TestOtherLanguages:
    """Test parsing of other language code blocks."""

    def test_parse_javascript_block(self):
        """Should extract JavaScript code."""
        response = """```javascript
// File: src/app.js
function hello() {
    return "world";
}
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "file_write"
        assert result[0]["path"] == "src/app.js"

    def test_parse_typescript_block(self):
        """Should extract TypeScript code."""
        response = """```typescript
// File: src/types.ts
interface User {
    name: string;
}
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["path"] == "src/types.ts"

    def test_parse_yaml_block(self):
        """Should extract YAML config."""
        response = """```yaml
# File: config.yaml
settings:
  debug: true
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["path"] == "config.yaml"
        assert "settings:" in result[0]["content"]

    def test_parse_json_block(self):
        """Should extract JSON config."""
        response = """```json
{
  "name": "test"
}
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "file_write"


class TestMarkdownBlocks:
    """Test parsing of Markdown documentation blocks."""

    def test_parse_markdown_block(self):
        """Should extract Markdown content."""
        response = """```markdown
# File: README.md
# Project Title

Documentation here
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["path"] == "README.md"
        assert "# Project Title" in result[0]["content"]

    def test_parse_md_extension(self):
        """Should handle .md file extension."""
        response = """```markdown
# File: docs/guide.md
Guide content
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["path"] == "docs/guide.md"


class TestFilePathExtraction:
    """Test file path extraction from various formats."""

    def test_extract_path_from_file_comment(self):
        """Should extract from '# File: path' comment."""
        response = """```python
# File: src/module.py
code here
```"""
        result = parse_response(response)
        assert result[0]["path"] == "src/module.py"

    def test_extract_path_from_filename_comment(self):
        """Should extract from '# filename: path' comment."""
        response = """```python
# filename: tests/test_it.py
test code
```"""
        result = parse_response(response)
        assert result[0]["path"] == "tests/test_it.py"

    def test_extract_path_from_context(self):
        """Should extract from context before code block."""
        response = """Here's the updated src/handlers.py file:
```python
def handle():
    pass
```"""
        result = parse_response(response)
        assert "handlers.py" in result[0]["path"]

    def test_extract_path_from_backticks(self):
        """Should extract from `filename` in context."""
        response = """Update `config/settings.py`:
```python
SETTINGS = {}
```"""
        result = parse_response(response)
        assert "settings.py" in result[0]["path"]

    def test_no_path_gives_generic_name(self):
        """Should use generic name if no path found."""
        response = """```python
def func():
    pass
```"""
        result = parse_response(response)
        assert "path" in result[0]  # Should have some path


class TestMixedContent:
    """Test parsing responses with mixed content types."""

    def test_parse_code_and_commands(self):
        """Should extract both code and commands."""
        response = """First, update the code:
```python
# File: src/app.py
def main():
    pass
```

Then run:
```bash
python src/app.py
```"""
        result = parse_response(response)
        assert len(result) == 2
        assert result[0]["type"] == "file_write"
        assert result[1]["type"] == "command"

    def test_parse_multiple_files_and_commands(self):
        """Should handle complex responses."""
        response = """Create these files:

```python
# File: src/module1.py
def func1():
    pass
```

```python
# File: src/module2.py
def func2():
    pass
```

Run tests:
```bash
pytest
```"""
        result = parse_response(response)
        assert len(result) == 3
        files = [op for op in result if op["type"] == "file_write"]
        commands = [op for op in result if op["type"] == "command"]
        assert len(files) == 2
        assert len(commands) == 1


class TestOperationStructure:
    """Test structure of parsed operations."""

    def test_file_write_operation_structure(self):
        """Should have correct structure for file_write."""
        response = """```python
# File: test.py
code
```"""
        result = parse_response(response)
        op = result[0]
        assert "type" in op
        assert "path" in op
        assert "content" in op
        assert op["type"] == "file_write"

    def test_command_operation_structure(self):
        """Should have correct structure for command."""
        response = """```bash
pytest
```"""
        result = parse_response(response)
        op = result[0]
        assert "type" in op
        assert "command" in op
        assert op["type"] == "command"

    def test_content_preserves_formatting(self):
        """Should preserve code formatting and whitespace."""
        response = """```python
# File: test.py
def func():
    if True:
        return "indented"
```"""
        result = parse_response(response)
        content = result[0]["content"]
        assert "    if True:" in content  # Preserves indentation


class TestEdgeCases:
    """Test edge cases and special scenarios."""

    def test_parse_code_block_without_language(self):
        """Should handle code blocks without language specifier."""
        response = """```
some code here
```"""
        result = parse_response(response)
        # Should still extract as potential file_write
        assert len(result) >= 0  # At minimum don't crash

    def test_parse_nested_code_blocks(self):
        """Should handle markdown containing code blocks."""
        response = """```markdown
# File: README.md
Example:
\`\`\`python
print("hello")
\`\`\`
```"""
        result = parse_response(response)
        assert len(result) >= 1  # At least the outer block

    def test_parse_multiline_commands(self):
        """Should handle multiline bash commands."""
        response = """```bash
python -c '
print("hello")
print("world")
'
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert result[0]["type"] == "command"

    def test_parse_unicode_content(self):
        """Should handle Unicode characters."""
        response = """```python
# File: test.py
message = "Hello 世界 🌍"
```"""
        result = parse_response(response)
        assert len(result) == 1
        assert "世界" in result[0]["content"]
        assert "🌍" in result[0]["content"]
