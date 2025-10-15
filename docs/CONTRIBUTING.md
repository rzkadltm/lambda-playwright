# Contributing Guide

## Running Tests

### Run all tests:
```bash
pytest tests/test_playwright_service.py -v
```

### Run tests with coverage:
```bash
pytest tests/test_playwright_service.py --cov=container.playwright_service --cov-report=html
```

### Run specific test:
```bash
pytest tests/test_playwright_service.py::TestPlaywrightServiceInit::test_init_default_params -v
```

## Code Quality Checks

### Format code:
```bash
black container/ tests/
isort --profile black container/ tests/
```

### Lint code:
```bash
flake8 container/ --max-line-length=100 --extend-ignore=E203,W503
```

### Type checking:
```bash
mypy container/ --ignore-missing-imports
```

### Security scan:
```bash
bandit -r container/ -c pyproject.toml
```

## Making Changes

1. **Create a new branch:**
```bash
git checkout -b feature/your-feature-name
```

2. **Make your changes**
   - Write code
   - Add/update tests
   - Ensure tests pass
   - Update documentation if needed

3. **Run pre-commit checks manually:**
```bash
pre-commit run --all-files
```

4. **Commit your changes:**
```bash
git add .
git commit -m "Description of changes"
```
Pre-commit hooks will run automatically.

5. **Push and create PR:**
```bash
git push origin feature/your-feature-name
```

## Pull Request Guidelines

- Ensure all tests pass ✅
- Code coverage should be at least 80% 📊
- Follow PEP 8 style guidelines 📝
- Update documentation for API changes 📚
- Add tests for new features 🧪
- Keep commits atomic and well-described 💬

## CI/CD Pipeline

When you open a PR, GitHub Actions will automatically:
- Run tests on multiple Python versions (3.9, 3.10, 3.11, 3.12)
- Check code coverage (must be ≥80%)
- Run linting and formatting checks
- Perform security scans
- Report results in the PR

## Testing Specific Services

If you modify `playwright_service.py`, the following tests will run:
```bash
pytest tests/test_playwright_service.py --cov=container.playwright_service --cov-fail-under=80
```

## Skip Pre-commit Hooks (Not Recommended)

In rare cases, you can skip hooks:
```bash
git commit --no-verify -m "Your message"
```

**Note:** CI checks will still run on the PR!

## Need Help?

- Check existing issues and PRs
- Read the documentation
- Ask questions in discussions