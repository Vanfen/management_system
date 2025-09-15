# CSS Organization Structure

This directory contains organized CSS files split by page/functionality for better maintainability and performance.

## File Structure

### Base CSS
- **`base.css`** - Core styles shared across all pages
  - CSS variables and color scheme
  - Global styles (body, fonts)
  - Common UI components (buttons, cards, forms)
  - Navbar and sidebar styles
  - Toast notifications and loading spinners
  - Login/register page styling
  - Avatar elements and utility classes

### Page-Specific CSS
- **`dashboard.css`** - Dashboard page styles
  - Statistics cards and dashboard layout
  - Dashboard message items and activity feeds
  - Dashboard-specific responsive styles

- **`customer-chat.css`** - Customer chat interface styles
  - Professional chat interface design
  - Message bubbles and input areas
  - File preview and attachment styles
  - Setup alerts and connection status
  - Mobile-responsive chat layout

- **`invoice-template.css`** - Invoice template styles
  - Print/PDF invoice layout
  - Invoice table and formatting styles
  - Print-specific media queries

- **`customers.css`** - Customer management page styles
  - Customer cards and grid layouts
  - Customer status indicators
  - Filter and search components
  - Customer profile and detail views

- **`invoices.css`** - Invoice management page styles
  - Invoice grid and card layouts
  - Invoice status styling
  - Summary cards and filters
  - Invoice form components

- **`users.css`** - User management page styles
  - User cards and profile layouts
  - Role indicators and permissions
  - User filters and management components

- **`company.css`** - Company settings page styles
  - Company form styling and validation
  - Logo upload and preview components
  - Company information display cards
  - Form validation feedback styles

## Usage Guidelines

### Including CSS in Templates

1. **Always include base.css** in every template (already included in base.html)
2. **Add page-specific CSS** using the `extra_css` block:

```html
{% block extra_css %}
<link rel="stylesheet" href="{{ url_for('static', path='/css/page-name.css') }}">
{% endblock %}
```

### Adding New Styles

1. **Shared styles** → Add to `base.css`
2. **Page-specific styles** → Add to respective page CSS file
3. **New page** → Create new CSS file following naming convention

### CSS Variables

All CSS files use variables defined in `base.css`:
- Color scheme: `--primary-color`, `--secondary-color`, etc.
- Spacing: `--spacing-xs`, `--spacing-sm`, etc.
- Border radius: `--border-radius`, `--border-radius-sm`, etc.
- Box shadows: `--shadow-sm`, `--shadow-md`, etc.

### Performance Benefits

- **Reduced bundle size** - Pages only load CSS they need
- **Better caching** - Unchanged page styles remain cached
- **Easier maintenance** - Clear separation of concerns
- **Improved debugging** - Easier to locate style issues

### Migration from style.css

The original `style.css` has been split into these organized files while maintaining all existing functionality. All templates have been updated to use the new structure.

## File Dependencies

```
base.css (required for all pages)
├── dashboard.css (dashboard page)
├── customer-chat.css (chat interface)
├── invoice-template.css (invoice PDFs)
├── customers.css (customer management)
├── invoices.css (invoice management)
├── users.css (user management)
└── company.css (company settings)
```

## Browser Support

All CSS files use modern CSS features with fallbacks:
- CSS Custom Properties (variables)
- CSS Grid and Flexbox
- Modern color functions
- Responsive design with media queries 