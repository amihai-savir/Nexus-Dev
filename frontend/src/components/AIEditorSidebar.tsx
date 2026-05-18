import { useState, useRef, useEffect, useCallback } from 'react';
import { Editor } from '@tiptap/react';
import {
  Sparkles, Send, X, Wand2, Eraser, BookOpen, PenLine,
  Loader2, ChevronDown, RotateCcw, Check, Copy,
} from 'lucide-react';
import { aiApi } from '../services/api';

interface AIEditorSidebarProps {
  editor: Editor;
  isOpen: boolean;
  onClose: () => void;
  fullPageHtml?: string;
}

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  html?: string; // AI-returned HTML for apply
  timestamp: Date;
  applied?: boolean;
}

const QUICK_ACTIONS = [
  { id: 'enhance', label: 'Enhance', icon: Sparkles, instruction: 'Enhance this text — make it clearer, more engaging, and professional.' },
  { id: 'simplify', label: 'Simplify', icon: Eraser, instruction: 'Simplify this text — use shorter sentences and simpler words.' },
  { id: 'expand', label: 'Expand', icon: BookOpen, instruction: 'Expand this text with more detail and examples.' },
  { id: 'grammar', label: 'Fix Grammar', icon: PenLine, instruction: 'Fix all grammar, spelling, and punctuation errors. Keep meaning identical.' },
  { id: 'professional', label: 'Professional', icon: Wand2, instruction: 'Rewrite in a professional, business-appropriate tone.' },
];

export default function AIEditorSidebar({ editor, isOpen, onClose, fullPageHtml }: AIEditorSidebarProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [showQuickActions, setShowQuickActions] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    if (isOpen) inputRef.current?.focus();
  }, [isOpen]);

  const getSelectedHtml = useCallback((): string => {
    const { from, to, empty } = editor.state.selection;
    if (empty) return '';
    // Use the DOM selection to grab the rendered HTML from the editor view
    const domSel = window.getSelection();
    if (domSel && domSel.rangeCount > 0) {
      const range = domSel.getRangeAt(0);
      const div = document.createElement('div');
      div.appendChild(range.cloneContents());
      return div.innerHTML;
    }
    // Fallback to plain text
    return editor.state.doc.textBetween(from, to, '\n');
  }, [editor]);

  const getSelectedText = useCallback((): string => {
    const { from, to, empty } = editor.state.selection;
    if (empty) return '';
    return editor.state.doc.textBetween(from, to, ' ');
  }, [editor]);

  const applyAIResult = useCallback((html: string, messageId: string) => {
    const { from, to, empty } = editor.state.selection;
    if (empty) {
      // No selection — insert at cursor
      editor.chain().focus().insertContent(html).run();
    } else {
      // Replace selection with AI result
      editor.chain().focus().deleteRange({ from, to }).insertContentAt(from, html).run();
    }
    setMessages(prev => prev.map(m => m.id === messageId ? { ...m, applied: true } : m));
  }, [editor]);

  const sendMessage = useCallback(async (instruction: string) => {
    const selectedHtml = getSelectedHtml();
    const selectedText = getSelectedText();

    // Add user message
    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: instruction + (selectedText ? `\n\n_Selected: "${selectedText.slice(0, 100)}${selectedText.length > 100 ? '...' : ''}"_` : '\n\n_No text selected — will generate new content._'),
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      let result: string;
      if (selectedHtml) {
        const resp = await aiApi.inlineEdit(selectedHtml, instruction, fullPageHtml);
        result = resp.data.content;
      } else {
        const resp = await aiApi.generate(instruction, fullPageHtml?.slice(0, 2000));
        result = resp.data.content;
      }

      const aiMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: stripHtmlForPreview(result),
        html: result,
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, aiMsg]);
    } catch (err: any) {
      const errMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'system',
        content: `Error: ${err?.response?.data?.detail || err.message || 'AI request failed'}`,
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, errMsg]);
    } finally {
      setLoading(false);
    }
  }, [getSelectedHtml, getSelectedText, fullPageHtml]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    sendMessage(input.trim());
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="ai-sidebar">
      {/* Header */}
      <div className="ai-sidebar-header">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-indigo-500" />
          <span className="font-semibold text-sm text-gray-900">AI Writing Assistant</span>
        </div>
        <button onClick={onClose} className="p-1 hover:bg-gray-100 rounded">
          <X className="w-4 h-4 text-gray-500" />
        </button>
      </div>

      {/* Quick Actions */}
      {showQuickActions && (
        <div className="ai-sidebar-quick">
          <p className="text-xs text-gray-500 mb-2 px-1">
            {getSelectedText() ? 'Quick actions on selected text:' : 'Select text first, or type a prompt below:'}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {QUICK_ACTIONS.map(action => (
              <button
                key={action.id}
                onClick={() => sendMessage(action.instruction)}
                disabled={loading}
                className="ai-quick-btn"
              >
                <action.icon className="w-3 h-3" />
                {action.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="ai-sidebar-messages">
        {messages.length === 0 && (
          <div className="text-center py-8 text-gray-400">
            <Sparkles className="w-8 h-8 mx-auto mb-2 opacity-40" />
            <p className="text-sm">Select text and ask AI to edit it,</p>
            <p className="text-sm">or type a prompt to generate content.</p>
          </div>
        )}
        {messages.map(msg => (
          <div key={msg.id} className={`ai-msg ai-msg-${msg.role}`}>
            {msg.role === 'user' && (
              <div className="ai-msg-user-bubble">
                <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
              </div>
            )}
            {msg.role === 'assistant' && (
              <div className="ai-msg-ai-bubble">
                <p className="text-sm whitespace-pre-wrap mb-2">{msg.content}</p>
                <div className="flex gap-1.5">
                  {!msg.applied ? (
                    <button
                      onClick={() => applyAIResult(msg.html || '', msg.id)}
                      className="ai-apply-btn"
                    >
                      <Check className="w-3 h-3" />
                      Apply
                    </button>
                  ) : (
                    <span className="text-xs text-green-600 flex items-center gap-1">
                      <Check className="w-3 h-3" /> Applied
                    </span>
                  )}
                  <button
                    onClick={() => navigator.clipboard.writeText(msg.html || msg.content)}
                    className="ai-copy-btn"
                  >
                    <Copy className="w-3 h-3" />
                    Copy
                  </button>
                </div>
              </div>
            )}
            {msg.role === 'system' && (
              <div className="ai-msg-system">
                <p className="text-xs text-red-600">{msg.content}</p>
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-2 p-3 text-indigo-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span className="text-sm">AI is thinking...</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="ai-sidebar-input">
        <textarea
          ref={inputRef}
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask AI to edit, rewrite, or generate..."
          rows={2}
          className="ai-input-textarea"
        />
        <button
          type="submit"
          disabled={!input.trim() || loading}
          className="ai-send-btn"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}

// ── Helpers ─────────────────────────────────────────────────────

function stripHtmlForPreview(html: string): string {
  const tmp = document.createElement('div');
  tmp.innerHTML = html;
  const text = tmp.textContent || tmp.innerText || '';
  return text.length > 300 ? text.slice(0, 300) + '...' : text;
}
