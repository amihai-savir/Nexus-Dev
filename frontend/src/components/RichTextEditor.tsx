import { useEditor, EditorContent } from '@tiptap/react';
import { BubbleMenu } from '@tiptap/react/menus';
import StarterKit from '@tiptap/starter-kit';
import { Table } from '@tiptap/extension-table';
import { TableRow } from '@tiptap/extension-table-row';
import { TableCell } from '@tiptap/extension-table-cell';
import { TableHeader } from '@tiptap/extension-table-header';
import { Image } from '@tiptap/extension-image';
import { Link } from '@tiptap/extension-link';
import { TextAlign } from '@tiptap/extension-text-align';
import { Color } from '@tiptap/extension-color';
import { TextStyle } from '@tiptap/extension-text-style';
import { Highlight } from '@tiptap/extension-highlight';
import { Underline } from '@tiptap/extension-underline';
import { Subscript } from '@tiptap/extension-subscript';
import { Superscript } from '@tiptap/extension-superscript';
import { Placeholder } from '@tiptap/extension-placeholder';
import { Dropcursor } from '@tiptap/extension-dropcursor';
import { Typography } from '@tiptap/extension-typography';
import { FontFamily } from '@tiptap/extension-font-family';
import { Node, mergeAttributes } from '@tiptap/core';
import {
  Bold, Italic, Underline as UnderlineIcon, Strikethrough, Code,
  Heading1, Heading2, Heading3, List, ListOrdered, Quote, Minus,
  Undo, Redo, AlignLeft, AlignCenter, AlignRight, AlignJustify,
  Table as TableIcon, Image as ImageIcon, Link as LinkIcon, Highlighter,
  Palette, Type, Paperclip, FileText, Download, X, Upload,
  ChevronDown, Plus, Sparkles, Wand2, Eraser, PenLine,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import AIEditorSidebar from './AIEditorSidebar';
import { aiApi } from '../services/api';

// ── Custom FileAttachment Node ──────────────────────────────────
// Renders as an inline downloadable card in the editor body
const FileAttachment = Node.create({
  name: 'fileAttachment',
  group: 'block',
  atom: true,

  addAttributes() {
    return {
      fileName: { default: '' },
      fileSize: { default: '' },
      fileUrl: { default: '' },
      fileType: { default: '' },
      isImage: { default: false },
      previewUrl: { default: '' },
      width: { default: 300 },
    };
  },

  parseHTML() {
    return [{ tag: 'div[data-file-attachment]' }];
  },

  renderHTML({ HTMLAttributes }) {
    return ['div', mergeAttributes(HTMLAttributes, { 'data-file-attachment': '' })];
  },

  addNodeView() {
    return ({ node, getPos, editor }) => {
      const dom = document.createElement('div');
      dom.classList.add('file-attachment-wrapper');
      dom.setAttribute('draggable', 'false');
      dom.contentEditable = 'false';
      dom.style.width = node.attrs.width + 'px';

      const isImg = node.attrs.isImage;
      const preview = node.attrs.previewUrl || node.attrs.fileUrl;

      if (isImg && preview) {
        // Image preview card
        dom.innerHTML = `
          <div class="file-card file-card-image">
            <img src="${preview}" alt="${node.attrs.fileName}" class="file-card-preview" />
            <div class="file-card-caption">
              <span class="file-card-name">${node.attrs.fileName}</span>
              <span class="file-card-size">${node.attrs.fileSize}</span>
            </div>
            <div class="file-card-resize">
              <div class="resize-handle resize-handle-right" data-resize="right"></div>
            </div>
          </div>
        `;
      } else {
        // Generic file card
        const icon = getFileIcon(node.attrs.fileType);
        dom.innerHTML = `
          <div class="file-card file-card-file">
            <div class="file-card-icon">${icon}</div>
            <div class="file-card-info">
              <span class="file-card-name">${node.attrs.fileName}</span>
              <span class="file-card-size">${node.attrs.fileSize}</span>
            </div>
            <a href="${node.attrs.fileUrl}" download="${node.attrs.fileName}" class="file-card-download" title="Download">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            </a>
          </div>
        `;
      }

      // Resize handling for images
      if (isImg) {
        let startX = 0;
        let startWidth = 0;
        const onMouseDown = (e: MouseEvent) => {
          e.preventDefault();
          startX = e.clientX;
          startWidth = dom.offsetWidth;
          const onMouseMove = (e: MouseEvent) => {
            const newWidth = Math.max(100, Math.min(800, startWidth + (e.clientX - startX)));
            dom.style.width = newWidth + 'px';
          };
          const onMouseUp = (e: MouseEvent) => {
            document.removeEventListener('mousemove', onMouseMove);
            document.removeEventListener('mouseup', onMouseUp);
            const pos = typeof getPos === 'function' ? getPos() : null;
            if (pos !== null && pos !== undefined && editor) {
              const newWidth = Math.max(100, Math.min(800, startWidth + (e.clientX - startX)));
              editor.view.dispatch(
                editor.view.state.tr.setNodeMarkup(pos, undefined, {
                  ...node.attrs,
                  width: newWidth,
                })
              );
            }
          };
          document.addEventListener('mousemove', onMouseMove);
          document.addEventListener('mouseup', onMouseUp);
        };
        const handle = dom.querySelector('.resize-handle-right');
        handle?.addEventListener('mousedown', onMouseDown as EventListener);
      }

      return { dom };
    };
  },
});

function getFileIcon(fileType: string): string {
  if (fileType.includes('pdf')) return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
  if (fileType.includes('word') || fileType.includes('doc')) return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#3b82f6" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
  if (fileType.includes('sheet') || fileType.includes('xls')) return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
  if (fileType.includes('zip') || fileType.includes('rar')) return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#f59e0b" stroke-width="2"><path d="M21 8v13H3V8"/><path d="M1 3h22v5H1z"/><path d="M10 12h4"/></svg>';
  return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#6b7280" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
}

function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

// ── Props ───────────────────────────────────────────────────────
interface RichTextEditorProps {
  content: string;
  onChange: (html: string) => void;
  editable?: boolean;
  onFileUpload?: (file: File) => Promise<{ url: string; id: number } | null>;
  placeholder?: string;
  showAISidebar?: boolean;
  onToggleAISidebar?: (open: boolean) => void;
}

export default function RichTextEditor({
  content,
  onChange,
  editable = true,
  onFileUpload,
  placeholder = 'Start writing... Use "/" for commands',
  showAISidebar: externalSidebar,
  onToggleAISidebar,
}: RichTextEditorProps) {
  const [showLinkInput, setShowLinkInput] = useState(false);
  const [linkUrl, setLinkUrl] = useState('');
  const [showColorPicker, setShowColorPicker] = useState(false);
  const [showFontMenu, setShowFontMenu] = useState(false);
  const [showBlockMenu, setShowBlockMenu] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [aiSidebarOpen, setAiSidebarOpen] = useState(false);
  const [contextMenu, setContextMenu] = useState<{ x: number; y: number } | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const editorWrapperRef = useRef<HTMLDivElement>(null);

  const isAISidebarOpen = externalSidebar ?? aiSidebarOpen;
  const toggleAISidebar = (open: boolean) => {
    setAiSidebarOpen(open);
    onToggleAISidebar?.(open);
  };

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [1, 2, 3] },
        dropcursor: false,
      }),
      Table.configure({ resizable: true }),
      TableRow,
      TableCell,
      TableHeader,
      Image.configure({ inline: false, allowBase64: true }),
      Link.configure({
        openOnClick: false,
        HTMLAttributes: { class: 'editor-link' },
      }),
      TextAlign.configure({ types: ['heading', 'paragraph'] }),
      Color,
      TextStyle,
      FontFamily.configure({ types: ['textStyle'] }),
      Highlight.configure({ multicolor: true }),
      Underline,
      Subscript,
      Superscript,
      Typography,
      Dropcursor.configure({ color: '#6366f1', width: 2 }),
      Placeholder.configure({ placeholder }),
      FileAttachment,
    ],
    content,
    editable,
    onUpdate: ({ editor: ed }) => {
      onChange(ed.getHTML());
    },
    editorProps: {
      attributes: {
        class: 'nexus-editor-content',
      },
      handleDrop: (view, event) => {
        if (!event.dataTransfer?.files?.length) return false;
        event.preventDefault();
        const files = Array.from(event.dataTransfer.files);
        files.forEach((file) => handleFileDrop(file));
        return true;
      },
      handlePaste: (view, event) => {
        if (!event.clipboardData?.files?.length) return false;
        const files = Array.from(event.clipboardData.files);
        files.forEach((file) => handleFileDrop(file));
        return true;
      },
    },
  });

  // Sync editable prop
  useEffect(() => {
    if (editor && editor.isEditable !== editable) {
      editor.setEditable(editable);
    }
  }, [editor, editable]);

  // Sync content when switching pages
  useEffect(() => {
    if (editor && content !== editor.getHTML()) {
      editor.commands.setContent(content);
    }
  }, [content]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleFileDrop = useCallback(async (file: File) => {
    if (!editor) return;
    const isImage = file.type.startsWith('image/');

    if (isImage) {
      // For images, create a base64 preview or upload
      if (onFileUpload) {
        const result = await onFileUpload(file);
        if (result) {
          editor.chain().focus().insertContent({
            type: 'fileAttachment',
            attrs: {
              fileName: file.name,
              fileSize: formatBytes(file.size),
              fileUrl: result.url,
              fileType: file.type,
              isImage: true,
              previewUrl: result.url,
              width: 400,
            },
          }).run();
        }
      } else {
        // Base64 fallback for local preview
        const reader = new FileReader();
        reader.onload = () => {
          editor.chain().focus().insertContent({
            type: 'fileAttachment',
            attrs: {
              fileName: file.name,
              fileSize: formatBytes(file.size),
              fileUrl: reader.result as string,
              fileType: file.type,
              isImage: true,
              previewUrl: reader.result as string,
              width: 400,
            },
          }).run();
        };
        reader.readAsDataURL(file);
      }
    } else {
      // Non-image files
      if (onFileUpload) {
        const result = await onFileUpload(file);
        if (result) {
          editor.chain().focus().insertContent({
            type: 'fileAttachment',
            attrs: {
              fileName: file.name,
              fileSize: formatBytes(file.size),
              fileUrl: result.url,
              fileType: file.type,
              isImage: false,
            },
          }).run();
        }
      } else {
        editor.chain().focus().insertContent({
          type: 'fileAttachment',
          attrs: {
            fileName: file.name,
            fileSize: formatBytes(file.size),
            fileUrl: '#',
            fileType: file.type,
            isImage: false,
          },
        }).run();
      }
    }
  }, [editor, onFileUpload]);

  const handleFileInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files) return;
    Array.from(files).forEach((file) => handleFileDrop(file));
    e.target.value = '';
  }, [handleFileDrop]);

  const addLink = useCallback(() => {
    if (!editor || !linkUrl) return;
    editor.chain().focus().setLink({ href: linkUrl }).run();
    setShowLinkInput(false);
    setLinkUrl('');
  }, [editor, linkUrl]);

  const setColor = useCallback((color: string) => {
    if (!editor) return;
    editor.chain().focus().setColor(color).run();
    setShowColorPicker(false);
  }, [editor]);

  // ── Right-click context menu handler ─────────────────────────
  const handleContextMenu = useCallback((e: React.MouseEvent) => {
    if (!editor || !editable) return;
    const { empty } = editor.state.selection;
    if (empty) return; // only show when text is selected
    e.preventDefault();
    setContextMenu({ x: e.clientX, y: e.clientY });
  }, [editor, editable]);

  const closeContextMenu = useCallback(() => setContextMenu(null), []);

  useEffect(() => {
    if (contextMenu) {
      const handler = () => setContextMenu(null);
      document.addEventListener('click', handler);
      return () => document.removeEventListener('click', handler);
    }
  }, [contextMenu]);

  const aiQuickAction = useCallback(async (instruction: string) => {
    if (!editor) return;
    setContextMenu(null);
    const { from, to, empty } = editor.state.selection;
    if (empty) return;

    // Grab selected HTML from DOM
    const domSel = window.getSelection();
    let selectedHtml = '';
    if (domSel && domSel.rangeCount > 0) {
      const range = domSel.getRangeAt(0);
      const div = document.createElement('div');
      div.appendChild(range.cloneContents());
      selectedHtml = div.innerHTML;
    }
    if (!selectedHtml) selectedHtml = editor.state.doc.textBetween(from, to, '\n');

    setAiLoading(true);
    try {
      const resp = await aiApi.inlineEdit(selectedHtml, instruction, editor.getHTML());
      const newHtml = resp.data.content;
      editor.chain().focus().deleteRange({ from, to }).insertContentAt(from, newHtml).run();
    } catch (err) {
      console.error('AI inline edit failed:', err);
    } finally {
      setAiLoading(false);
    }
  }, [editor]);

  const insertBlock = useCallback((type: string) => {
    if (!editor) return;
    setShowBlockMenu(false);
    switch (type) {
      case 'h1': editor.chain().focus().toggleHeading({ level: 1 }).run(); break;
      case 'h2': editor.chain().focus().toggleHeading({ level: 2 }).run(); break;
      case 'h3': editor.chain().focus().toggleHeading({ level: 3 }).run(); break;
      case 'bullet': editor.chain().focus().toggleBulletList().run(); break;
      case 'ordered': editor.chain().focus().toggleOrderedList().run(); break;
      case 'quote': editor.chain().focus().toggleBlockquote().run(); break;
      case 'code': editor.chain().focus().toggleCodeBlock().run(); break;
      case 'hr': editor.chain().focus().setHorizontalRule().run(); break;
      case 'table': editor.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run(); break;
      case 'file': fileInputRef.current?.click(); break;
    }
  }, [editor]);

  if (!editor) {
    return <div className="nexus-editor-loading">Loading editor...</div>;
  }

  const currentFont = editor.getAttributes('textStyle').fontFamily || 'Default';
  const fonts = [
    { label: 'Default', value: '' },
    { label: 'Serif', value: 'Georgia, serif' },
    { label: 'Mono', value: 'JetBrains Mono, monospace' },
    { label: 'Inter', value: 'Inter, sans-serif' },
    { label: 'System', value: '-apple-system, sans-serif' },
  ];

  const colors = [
    { label: 'Default', value: '' },
    { label: 'Gray', value: '#6b7280' },
    { label: 'Red', value: '#ef4444' },
    { label: 'Orange', value: '#f97316' },
    { label: 'Green', value: '#22c55e' },
    { label: 'Blue', value: '#3b82f6' },
    { label: 'Purple', value: '#a855f7' },
    { label: 'Pink', value: '#ec4899' },
  ];

  return (
    <div className="flex">
    <div
      ref={editorWrapperRef}
      className={`nexus-editor flex-1 ${isDragging ? 'nexus-editor-dragging' : ''}`}
      onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={() => setIsDragging(false)}
      onContextMenu={handleContextMenu}
    >
      {/* Floating Toolbar (shows on text selection — like Medium) */}
      {editor && editable && (
        <BubbleMenu
          editor={editor}
          className="nexus-bubble-menu"
        >
          <BubbleBtn
            onClick={() => editor.chain().focus().toggleBold().run()}
            active={editor.isActive('bold')}
            title="Bold"
          >
            <Bold className="w-4 h-4" />
          </BubbleBtn>
          <BubbleBtn
            onClick={() => editor.chain().focus().toggleItalic().run()}
            active={editor.isActive('italic')}
            title="Italic"
          >
            <Italic className="w-4 h-4" />
          </BubbleBtn>
          <BubbleBtn
            onClick={() => editor.chain().focus().toggleUnderline().run()}
            active={editor.isActive('underline')}
            title="Underline"
          >
            <UnderlineIcon className="w-4 h-4" />
          </BubbleBtn>
          <BubbleBtn
            onClick={() => editor.chain().focus().toggleStrike().run()}
            active={editor.isActive('strike')}
            title="Strike"
          >
            <Strikethrough className="w-4 h-4" />
          </BubbleBtn>
          <div className="nexus-bubble-divider" />
          <BubbleBtn
            onClick={() => editor.chain().focus().toggleCode().run()}
            active={editor.isActive('code')}
            title="Code"
          >
            <Code className="w-4 h-4" />
          </BubbleBtn>
          <BubbleBtn
            onClick={() => editor.chain().focus().toggleHighlight().run()}
            active={editor.isActive('highlight')}
            title="Highlight"
          >
            <Highlighter className="w-4 h-4" />
          </BubbleBtn>
          <div className="nexus-bubble-divider" />
          <BubbleBtn
            onClick={() => {
              setShowLinkInput(!showLinkInput);
            }}
            active={editor.isActive('link')}
            title="Link"
          >
            <LinkIcon className="w-4 h-4" />
          </BubbleBtn>
        </BubbleMenu>
      )}

      {/* Top Toolbar — clean, grouped */}
      {editable && (
        <div className="nexus-toolbar">
          {/* Block type selector */}
          <div className="relative">
            <button
              onClick={() => setShowBlockMenu(!showBlockMenu)}
              className="nexus-toolbar-select"
            >
              <Plus className="w-4 h-4" />
              <span className="text-sm">Insert</span>
              <ChevronDown className="w-3 h-3" />
            </button>
            {showBlockMenu && (
              <div className="nexus-dropdown">
                <DropItem icon="H1" label="Title" desc="Big section heading" onClick={() => insertBlock('h1')} />
                <DropItem icon="H2" label="Subtitle" desc="Medium heading" onClick={() => insertBlock('h2')} />
                <DropItem icon="H3" label="Small Heading" desc="Compact heading" onClick={() => insertBlock('h3')} />
                <div className="nexus-dropdown-divider" />
                <DropItem icon="UL" label="Bullet List" desc="Unordered list" onClick={() => insertBlock('bullet')} />
                <DropItem icon="OL" label="Numbered List" desc="Ordered list" onClick={() => insertBlock('ordered')} />
                <DropItem icon="BQ" label="Quote" desc="Highlight a quote" onClick={() => insertBlock('quote')} />
                <DropItem icon="CB" label="Code Block" desc="Display code" onClick={() => insertBlock('code')} />
                <div className="nexus-dropdown-divider" />
                <DropItem icon="TB" label="Table" desc="Insert a 3x3 table" onClick={() => insertBlock('table')} />
                <DropItem icon="HR" label="Divider" desc="Horizontal line" onClick={() => insertBlock('hr')} />
                <DropItem icon="FI" label="File / Image" desc="Drop a file into the page" onClick={() => insertBlock('file')} />
              </div>
            )}
          </div>

          <div className="nexus-toolbar-divider" />

          {/* Font family */}
          <div className="relative">
            <button onClick={() => setShowFontMenu(!showFontMenu)} className="nexus-toolbar-select">
              <Type className="w-4 h-4" />
              <span className="text-sm truncate max-w-[80px]">{currentFont === '' ? 'Default' : currentFont.split(',')[0]}</span>
              <ChevronDown className="w-3 h-3" />
            </button>
            {showFontMenu && (
              <div className="nexus-dropdown w-44">
                {fonts.map(f => (
                  <button
                    key={f.label}
                    onClick={() => {
                      if (f.value) {
                        editor.chain().focus().setFontFamily(f.value).run();
                      } else {
                        editor.chain().focus().unsetFontFamily().run();
                      }
                      setShowFontMenu(false);
                    }}
                    className="nexus-dropdown-item"
                    style={{ fontFamily: f.value || 'inherit' }}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="nexus-toolbar-divider" />

          {/* Text formatting */}
          <TBtn onClick={() => editor.chain().focus().toggleBold().run()} active={editor.isActive('bold')} title="Bold">
            <Bold className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleItalic().run()} active={editor.isActive('italic')} title="Italic">
            <Italic className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleUnderline().run()} active={editor.isActive('underline')} title="Underline">
            <UnderlineIcon className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleStrike().run()} active={editor.isActive('strike')} title="Strikethrough">
            <Strikethrough className="w-4 h-4" />
          </TBtn>

          <div className="nexus-toolbar-divider" />

          {/* Headings */}
          <TBtn onClick={() => editor.chain().focus().toggleHeading({ level: 1 }).run()} active={editor.isActive('heading', { level: 1 })} title="Title">
            <Heading1 className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()} active={editor.isActive('heading', { level: 2 })} title="Subtitle">
            <Heading2 className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()} active={editor.isActive('heading', { level: 3 })} title="Heading 3">
            <Heading3 className="w-4 h-4" />
          </TBtn>

          <div className="nexus-toolbar-divider" />

          {/* Lists + Quote */}
          <TBtn onClick={() => editor.chain().focus().toggleBulletList().run()} active={editor.isActive('bulletList')} title="Bullet List">
            <List className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleOrderedList().run()} active={editor.isActive('orderedList')} title="Numbered List">
            <ListOrdered className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().toggleBlockquote().run()} active={editor.isActive('blockquote')} title="Quote">
            <Quote className="w-4 h-4" />
          </TBtn>

          <div className="nexus-toolbar-divider" />

          {/* Alignment */}
          <TBtn onClick={() => editor.chain().focus().setTextAlign('left').run()} active={editor.isActive({ textAlign: 'left' })} title="Left">
            <AlignLeft className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().setTextAlign('center').run()} active={editor.isActive({ textAlign: 'center' })} title="Center">
            <AlignCenter className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().setTextAlign('right').run()} active={editor.isActive({ textAlign: 'right' })} title="Right">
            <AlignRight className="w-4 h-4" />
          </TBtn>

          <div className="nexus-toolbar-divider" />

          {/* Color */}
          <div className="relative">
            <TBtn onClick={() => setShowColorPicker(!showColorPicker)} active={showColorPicker} title="Text Color">
              <Palette className="w-4 h-4" />
            </TBtn>
            {showColorPicker && (
              <div className="nexus-dropdown p-2 w-40">
                <div className="grid grid-cols-4 gap-1.5">
                  {colors.map(c => (
                    <button
                      key={c.label}
                      onClick={() => c.value ? setColor(c.value) : (() => { editor.chain().focus().unsetColor().run(); setShowColorPicker(false); })()}
                      className="w-7 h-7 rounded-md border border-gray-200 hover:scale-110 transition-transform flex items-center justify-center"
                      style={{ backgroundColor: c.value || '#ffffff' }}
                      title={c.label}
                    >
                      {!c.value && <span className="text-xs text-gray-400">A</span>}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
          <TBtn onClick={() => editor.chain().focus().toggleHighlight().run()} active={editor.isActive('highlight')} title="Highlight">
            <Highlighter className="w-4 h-4" />
          </TBtn>

          <div className="nexus-toolbar-divider" />

          {/* File attachment */}
          <TBtn onClick={() => fileInputRef.current?.click()} title="Attach File / Image">
            <Paperclip className="w-4 h-4" />
          </TBtn>

          <div className="nexus-toolbar-divider" />

          {/* AI Assistant */}
          <TBtn
            onClick={() => toggleAISidebar(!isAISidebarOpen)}
            active={isAISidebarOpen}
            title="AI Writing Assistant"
          >
            <Sparkles className="w-4 h-4" />
          </TBtn>

          <div className="flex-1" />

          {/* Undo/Redo */}
          <TBtn onClick={() => editor.chain().focus().undo().run()} disabled={!editor.can().undo()} title="Undo">
            <Undo className="w-4 h-4" />
          </TBtn>
          <TBtn onClick={() => editor.chain().focus().redo().run()} disabled={!editor.can().redo()} title="Redo">
            <Redo className="w-4 h-4" />
          </TBtn>
        </div>
      )}

      {/* Drag-and-drop overlay */}
      {isDragging && editable && (
        <div className="nexus-drop-overlay">
          <Upload className="w-10 h-10 text-nexus-500 mb-2" />
          <p className="text-nexus-600 font-medium">Drop files here</p>
          <p className="text-sm text-gray-500">Images will show a preview. Files become downloadable cards.</p>
        </div>
      )}

      {/* Link input popup */}
      {showLinkInput && (
        <div className="nexus-link-popup">
          <input
            type="text"
            placeholder="Paste link URL..."
            value={linkUrl}
            onChange={(e) => setLinkUrl(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') addLink();
              if (e.key === 'Escape') setShowLinkInput(false);
            }}
            className="nexus-link-input"
            autoFocus
          />
          <button onClick={addLink} className="nexus-link-btn">
            <LinkIcon className="w-4 h-4" />
          </button>
          <button onClick={() => setShowLinkInput(false)} className="nexus-link-btn-cancel">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Editor Content */}
      <div className="nexus-editor-body">
        <EditorContent editor={editor} />
      </div>

      {/* Table Controls */}
      {editor.isActive('table') && editable && (
        <div className="nexus-table-controls">
          <button onClick={() => editor.chain().focus().addColumnBefore().run()} className="nexus-table-btn">+ Col Before</button>
          <button onClick={() => editor.chain().focus().addColumnAfter().run()} className="nexus-table-btn">+ Col After</button>
          <button onClick={() => editor.chain().focus().deleteColumn().run()} className="nexus-table-btn">- Col</button>
          <button onClick={() => editor.chain().focus().addRowBefore().run()} className="nexus-table-btn">+ Row Before</button>
          <button onClick={() => editor.chain().focus().addRowAfter().run()} className="nexus-table-btn">+ Row After</button>
          <button onClick={() => editor.chain().focus().deleteRow().run()} className="nexus-table-btn">- Row</button>
          <button onClick={() => editor.chain().focus().deleteTable().run()} className="nexus-table-btn nexus-table-btn-danger">Delete Table</button>
        </div>
      )}

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        onChange={handleFileInputChange}
        className="hidden"
        accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.rar,.txt,.csv,.json,.xml"
      />

      {/* AI Loading Overlay */}
      {aiLoading && (
        <div className="nexus-ai-loading">
          <Sparkles className="w-5 h-5 text-indigo-500 animate-pulse" />
          <span className="text-sm text-indigo-600">AI is rewriting...</span>
        </div>
      )}

      {/* Right-click AI Context Menu */}
      {contextMenu && (
        <div
          className="nexus-context-menu"
          style={{ top: contextMenu.y, left: contextMenu.x }}
        >
          <button className="nexus-ctx-item" onClick={() => aiQuickAction('Enhance this text — make it clearer, more engaging, and professional.')}>
            <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
            <span>Enhance with AI</span>
          </button>
          <button className="nexus-ctx-item" onClick={() => aiQuickAction('Simplify this text — use shorter sentences and simpler words.')}>
            <Eraser className="w-3.5 h-3.5 text-emerald-500" />
            <span>Simplify</span>
          </button>
          <button className="nexus-ctx-item" onClick={() => aiQuickAction('Expand this text with more detail and examples.')}>
            <Wand2 className="w-3.5 h-3.5 text-amber-500" />
            <span>Expand</span>
          </button>
          <button className="nexus-ctx-item" onClick={() => aiQuickAction('Fix all grammar, spelling, and punctuation errors.')}>
            <PenLine className="w-3.5 h-3.5 text-rose-500" />
            <span>Fix Grammar</span>
          </button>
          <div className="nexus-ctx-divider" />
          <button className="nexus-ctx-item" onClick={() => { setContextMenu(null); toggleAISidebar(true); }}>
            <Sparkles className="w-3.5 h-3.5 text-purple-500" />
            <span>Open AI Helper...</span>
          </button>
        </div>
      )}
    </div>

    {/* AI Sidebar */}
    {editor && isAISidebarOpen && (
      <AIEditorSidebar
        editor={editor}
        isOpen={isAISidebarOpen}
        onClose={() => toggleAISidebar(false)}
        fullPageHtml={editor.getHTML()}
      />
    )}
    </div>
  );
}

// ── Small UI Components ──────────────────────────────────────────

function TBtn({ onClick, active, disabled, title, children }: {
  onClick: () => void; active?: boolean; disabled?: boolean; title?: string; children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      title={title}
      className={`nexus-tbtn ${active ? 'nexus-tbtn-active' : ''} ${disabled ? 'nexus-tbtn-disabled' : ''}`}
    >
      {children}
    </button>
  );
}

function BubbleBtn({ onClick, active, title, children }: {
  onClick: () => void; active?: boolean; title?: string; children: React.ReactNode;
}) {
  return (
    <button onClick={onClick} title={title} className={`nexus-bubble-btn ${active ? 'nexus-bubble-btn-active' : ''}`}>
      {children}
    </button>
  );
}

function DropItem({ icon, label, desc, onClick }: {
  icon: string; label: string; desc: string; onClick: () => void;
}) {
  const iconMap: Record<string, string> = {
    H1: 'H1', H2: 'H2', H3: 'H3', UL: '•', OL: '1.', BQ: '"', CB: '</>',
    TB: '⊞', HR: '—', FI: '📎',
  };
  return (
    <button onClick={onClick} className="nexus-dropdown-item">
      <span className="nexus-dropdown-icon">{iconMap[icon] || icon}</span>
      <div>
        <div className="font-medium text-sm text-gray-900">{label}</div>
        <div className="text-xs text-gray-500">{desc}</div>
      </div>
    </button>
  );
}
