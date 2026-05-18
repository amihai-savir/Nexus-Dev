# Documents Feature - Quick Start Guide

## Getting Started

### 1. Create Your First Space

When you first open the Documents page, you'll see an empty state.

**Steps:**
1. Click the **"+"** button in the top-right of the sidebar
2. Or click **"Create Your First Space"** button
3. Enter a space name (e.g., "Engineering", "Product", "Marketing")
4. Optionally add a description
5. Click **"Create"**

**What is a Space?**
- A Space is the top-level container for organizing documents
- Think of it like a department or project area
- Example spaces: Engineering, Product, HR, Sales

### 2. Create Sections

Once you have a space, create sections to organize your content.

**Steps:**
1. Hover over a space name in the tree
2. Click the **"+"** button that appears
3. Enter section name (e.g., "Architecture", "API Docs", "Runbooks")
4. Click **"Create"**

**What is a Section?**
- Sections are folders within a space
- Use them to group related pages
- Example sections: Architecture, Processes, Guides, Meeting Notes

### 3. Create Pages

Now create pages within sections.

**Steps:**
1. Hover over a section name
2. Click the **"+"** button
3. Enter page title
4. Click **"Create"**
5. The page opens in edit mode automatically

**What is a Page?**
- A page is a document with rich text content
- Pages can have sub-pages (unlimited nesting)
- Each page has version history

### 4. Edit Pages

The rich text editor has all the features you need:

#### Text Formatting
- **Bold** (Ctrl+B)
- *Italic* (Ctrl+I)
- <u>Underline</u> (Ctrl+U)
- ~~Strikethrough~~
- `Inline code`

#### Headings
- H1, H2, H3 for document structure
- Click the heading buttons in toolbar

#### Lists
- Bullet lists
- Numbered lists
- Blockquotes

#### Alignment
- Left, Center, Right, Justify
- Works on paragraphs and headings

#### Colors & Highlighting
- 8 preset text colors
- Yellow highlighting
- Click palette icon to choose

#### Tables
- Click table icon to insert 3x3 table
- When cursor is in table, controls appear:
  - Add/delete rows
  - Add/delete columns
  - Delete entire table

#### Images & Links
- **Images**: Click image icon, paste URL
- **Links**: Select text, click link icon, enter URL
- **Horizontal rules**: Click minus icon

#### Special Formatting
- Subscript (H₂O)
- Superscript (x²)

#### Undo/Redo
- Undo: Ctrl+Z
- Redo: Ctrl+Y
- Full history maintained

### 5. Save Your Work

**Steps:**
1. Make your edits
2. Optionally enter a change summary (e.g., "Added API examples")
3. Click **"Save"**
4. Page is saved with new version

**Version History:**
- Every save creates a new version
- View versions: (coming soon)
- Compare versions: (coming soon)

### 6. File Attachments

Attach files to any page.

**Steps:**
1. Open a page
2. Click **"Attachments"** button
3. Click **"Upload File"**
4. Select file (up to 100MB)
5. File appears in attachments panel

**Supported Files:**
- Documents: PDF, Word, Excel, PowerPoint
- Images: JPG, PNG, GIF, WebP, SVG
- Archives: ZIP, TAR, GZIP
- Code: HTML, CSS, JS, JSON, XML

**Download/Delete:**
- Click download icon to download
- Click trash icon to delete

### 7. Page Permissions

Control who can view/edit pages.

**Steps:**
1. Open a page
2. Click **"Permissions"** button
3. View current permissions
4. (Grant permission UI coming soon)

**Permission Levels:**
- **VIEW**: Can read the page
- **COMMENT**: Can read and comment (coming soon)
- **EDIT**: Can read and edit
- **ADMIN**: Full control including permissions

**Default Behavior:**
- Page author always has ADMIN access
- Other users inherit space/section permissions

### 8. Create Sub-Pages

Create hierarchical page structures.

**Steps:**
1. Hover over a page in the tree
2. Click the **"+"** button
3. Enter sub-page title
4. Click **"Create"**

**Use Cases:**
- Meeting Notes → Weekly Meetings → 2026-05-18
- API Docs → REST API → Authentication → OAuth
- Runbooks → Deployment → Production → Rollback

### 9. Context Menu

Right-click on pages for quick actions.

**Available Actions:**
- **Open**: View/edit the page
- **Delete**: Remove the page (confirmation required)

## Tips & Best Practices

### Organization
- Use spaces for major areas (departments, projects)
- Use sections for categories within a space
- Use pages for actual content
- Use sub-pages for detailed breakdowns

### Naming
- Use clear, descriptive names
- Avoid abbreviations unless widely known
- Use consistent naming patterns

### Content
- Start with a heading (H1) for the page title
- Use H2/H3 for sections within the page
- Add tables for structured data
- Use lists for steps or items
- Attach files instead of pasting large content

### Collaboration
- Add change summaries when saving
- Use permissions to control access
- (Comments coming soon for discussions)

### Search
- All page content is searchable
- Use the global search to find pages
- Tags and metadata (coming soon)

## Keyboard Shortcuts

| Action | Shortcut |
|--------|----------|
| Bold | Ctrl+B |
| Italic | Ctrl+I |
| Underline | Ctrl+U |
| Undo | Ctrl+Z |
| Redo | Ctrl+Y |
| Save | (Click Save button) |

## Example: Creating a Technical Document

1. **Create Space**: "Engineering"
2. **Create Section**: "Architecture"
3. **Create Page**: "Microservices Overview"
4. **Add Content**:
   ```
   # Microservices Overview
   
   ## Introduction
   Our system uses a microservices architecture...
   
   ## Services
   - **Auth Service**: Handles authentication
   - **API Gateway**: Routes requests
   - **Data Service**: Manages data access
   
   ## Deployment
   [Insert deployment diagram image]
   ```
5. **Add Attachments**: Upload architecture diagram
6. **Create Sub-Pages**:
   - "Auth Service Details"
   - "API Gateway Configuration"
   - "Data Service Schema"
7. **Save** with summary: "Initial architecture documentation"

## Troubleshooting

### Can't See Create Space Button
- Make sure you're logged in
- Refresh the page
- Check browser console for errors

### Page Not Saving
- Check your internet connection
- Ensure you have edit permissions
- Try refreshing and editing again

### Attachments Not Uploading
- Check file size (max 100MB)
- Verify file type is supported
- Check backend logs for errors

### Tree Not Expanding
- Click the chevron icon to expand
- Refresh the page if tree is stuck
- Clear browser cache

## Coming Soon

- **Comments**: Discuss pages with team
- **@Mentions**: Notify specific users
- **Page templates**: Start with pre-defined structures
- **Export**: Export pages to PDF, Word, Markdown
- **AI Assistant**: Generate, improve, rewrite content
- **Advanced search**: Filter by author, date, tags
- **Page analytics**: View count, last viewed
- **Drag-and-drop**: Reorder pages in tree
- **Bulk operations**: Move, delete multiple pages

## Need Help?

- Check the API docs: http://localhost:8001/docs
- View backend logs: `backend/logs/`
- Report issues: (GitHub link coming soon)
