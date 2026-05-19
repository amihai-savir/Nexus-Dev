import { useState } from 'react';
import { ChevronRight, ChevronDown, FileText, Folder, FolderOpen, Plus, MoreVertical, Trash2, Edit } from 'lucide-react';

interface Space {
  id: number;
  name: string;
  slug: string;
}

interface Section {
  id: number;
  name: string;
  space_id: number;
  parent_section_id?: number;
}

interface Page {
  id: number;
  title: string;
  section_id: number;
  parent_page_id?: number;
  order_index: number;
}

interface DocumentTreeProps {
  spaces: Space[];
  sections: Section[];
  pages: Page[];
  selectedPageId?: number;
  selectedSectionId?: number;
  selectedSpaceId?: number;
  onPageSelect: (pageId: number) => void;
  onSectionSelect?: (sectionId: number) => void;
  onSpaceSelect?: (spaceId: number) => void;
  onCreatePage?: (sectionId: number, parentPageId?: number) => void;
  onCreateSection?: (spaceId: number) => void;
  onDeletePage?: (pageId: number) => void;
  onDeleteSection?: (sectionId: number) => void;
}

export default function DocumentTree({
  spaces,
  sections,
  pages,
  selectedPageId,
  selectedSectionId,
  selectedSpaceId,
  onPageSelect,
  onSectionSelect,
  onSpaceSelect,
  onCreatePage,
  onCreateSection,
  onDeletePage,
  onDeleteSection,
}: DocumentTreeProps) {
  const [expandedSpaces, setExpandedSpaces] = useState<Set<number>>(new Set());
  const [expandedSections, setExpandedSections] = useState<Set<number>>(new Set());
  const [expandedPages, setExpandedPages] = useState<Set<number>>(new Set());
  const [contextMenu, setContextMenu] = useState<{ x: number; y: number; type: string; id: number } | null>(null);

  const toggleSpace = (spaceId: number) => {
    const newExpanded = new Set(expandedSpaces);
    if (newExpanded.has(spaceId)) {
      newExpanded.delete(spaceId);
    } else {
      newExpanded.add(spaceId);
    }
    setExpandedSpaces(newExpanded);
  };

  const toggleSection = (sectionId: number) => {
    const newExpanded = new Set(expandedSections);
    if (newExpanded.has(sectionId)) {
      newExpanded.delete(sectionId);
    } else {
      newExpanded.add(sectionId);
    }
    setExpandedSections(newExpanded);
  };

  const togglePage = (pageId: number) => {
    const newExpanded = new Set(expandedPages);
    if (newExpanded.has(pageId)) {
      newExpanded.delete(pageId);
    } else {
      newExpanded.add(pageId);
    }
    setExpandedPages(newExpanded);
  };

  const getSectionsForSpace = (spaceId: number) => {
    return sections
      .filter(s => s.space_id === spaceId && !s.parent_section_id)
      .sort((a, b) => a.name.localeCompare(b.name));
  };

  const getPagesForSection = (sectionId: number) => {
    return pages
      .filter(p => p.section_id === sectionId && !p.parent_page_id)
      .sort((a, b) => a.order_index - b.order_index);
  };

  const getChildPages = (parentPageId: number) => {
    return pages
      .filter(p => p.parent_page_id === parentPageId)
      .sort((a, b) => a.order_index - b.order_index);
  };

  const handleContextMenu = (e: React.MouseEvent, type: string, id: number) => {
    e.preventDefault();
    e.stopPropagation();
    setContextMenu({ x: e.clientX, y: e.clientY, type, id });
  };

  const closeContextMenu = () => {
    setContextMenu(null);
  };

  const renderPage = (page: Page, depth: number = 0) => {
    const isExpanded = expandedPages.has(page.id);
    const isSelected = selectedPageId === page.id;
    const childPages = getChildPages(page.id);
    const hasChildren = childPages.length > 0;

    return (
      <div key={page.id} style={{ marginLeft: `${depth * 16}px` }}>
        <div
          className={`flex items-center gap-1 py-1.5 px-2 rounded cursor-pointer group ${
            isSelected ? 'bg-nexus-100 text-nexus-700' : 'hover:bg-gray-100'
          }`}
          onClick={() => onPageSelect(page.id)}
          onContextMenu={(e) => handleContextMenu(e, 'page', page.id)}
        >
          {hasChildren ? (
            <button
              onClick={(e) => {
                e.stopPropagation();
                togglePage(page.id);
              }}
              className="p-0.5 hover:bg-gray-200 rounded"
            >
              {isExpanded ? (
                <ChevronDown className="w-3.5 h-3.5" />
              ) : (
                <ChevronRight className="w-3.5 h-3.5" />
              )}
            </button>
          ) : (
            <div className="w-4" />
          )}
          <FileText className="w-4 h-4 text-blue-500 flex-shrink-0" />
          <span className="text-sm flex-1 truncate">{page.title}</span>
          {onCreatePage && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onCreatePage(page.section_id, page.id);
              }}
              className="opacity-0 group-hover:opacity-100 p-0.5 hover:bg-gray-200 rounded"
              title="Add child page"
            >
              <Plus className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
        {isExpanded && hasChildren && (
          <div>
            {childPages.map(child => renderPage(child, depth + 1))}
          </div>
        )}
      </div>
    );
  };

  const renderSection = (section: Section, depth: number = 0) => {
    const isExpanded = expandedSections.has(section.id);
    const sectionPages = getPagesForSection(section.id);

    return (
      <div key={section.id} style={{ marginLeft: `${depth * 16}px` }}>
        <div
          className={`flex items-center gap-1 py-1.5 px-2 rounded cursor-pointer group ${
            selectedSectionId === section.id ? 'bg-indigo-50 text-indigo-700' : 'hover:bg-gray-100'
          }`}
          onClick={() => {
            toggleSection(section.id);
            onSectionSelect?.(section.id);
          }}
          onContextMenu={(e) => handleContextMenu(e, 'section', section.id)}
        >
          <button className="p-0.5 hover:bg-gray-200 rounded">
            {isExpanded ? (
              <ChevronDown className="w-3.5 h-3.5" />
            ) : (
              <ChevronRight className="w-3.5 h-3.5" />
            )}
          </button>
          {isExpanded ? (
            <FolderOpen className="w-4 h-4 text-yellow-500 flex-shrink-0" />
          ) : (
            <Folder className="w-4 h-4 text-yellow-500 flex-shrink-0" />
          )}
          <span className="text-sm font-medium flex-1 truncate">{section.name}</span>
          {onCreatePage && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onCreatePage(section.id);
              }}
              className="opacity-0 group-hover:opacity-100 p-0.5 hover:bg-gray-200 rounded"
              title="Add page"
            >
              <Plus className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
        {isExpanded && (
          <div className="ml-4">
            {sectionPages.map(page => renderPage(page, 0))}
          </div>
        )}
      </div>
    );
  };

  const renderSpace = (space: Space) => {
    const isExpanded = expandedSpaces.has(space.id);
    const spaceSections = getSectionsForSpace(space.id);

    return (
      <div key={space.id} className="mb-2">
        <div
          className={`flex items-center gap-1 py-2 px-2 rounded cursor-pointer group ${
            selectedSpaceId === space.id ? 'bg-indigo-50 text-indigo-700' : 'hover:bg-gray-100'
          }`}
          onClick={() => {
            toggleSpace(space.id);
            onSpaceSelect?.(space.id);
          }}
        >
          <button className="p-0.5 hover:bg-gray-200 rounded">
            {isExpanded ? (
              <ChevronDown className="w-4 h-4" />
            ) : (
              <ChevronRight className="w-4 h-4" />
            )}
          </button>
          {isExpanded ? (
            <FolderOpen className="w-5 h-5 text-nexus-500 flex-shrink-0" />
          ) : (
            <Folder className="w-5 h-5 text-nexus-500 flex-shrink-0" />
          )}
          <span className="text-sm font-bold flex-1 truncate">{space.name}</span>
          {onCreateSection && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onCreateSection(space.id);
              }}
              className="opacity-0 group-hover:opacity-100 p-0.5 hover:bg-gray-200 rounded"
              title="Add section"
            >
              <Plus className="w-4 h-4" />
            </button>
          )}
        </div>
        {isExpanded && (
          <div className="ml-2">
            {spaceSections.map(section => renderSection(section, 0))}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="relative">
      <div className="space-y-1">
        {spaces.map(space => renderSpace(space))}
      </div>

      {/* Context Menu */}
      {contextMenu && (
        <>
          <div
            className="fixed inset-0 z-40"
            onClick={closeContextMenu}
          />
          <div
            className="fixed z-50 bg-white border border-gray-200 rounded-lg shadow-lg py-1 min-w-[160px]"
            style={{ left: contextMenu.x, top: contextMenu.y }}
          >
            {contextMenu.type === 'page' && (
              <>
                <button
                  onClick={() => {
                    onPageSelect(contextMenu.id);
                    closeContextMenu();
                  }}
                  className="w-full px-4 py-2 text-left text-sm hover:bg-gray-100 flex items-center gap-2"
                >
                  <Edit className="w-4 h-4" />
                  Open
                </button>
                {onDeletePage && (
                  <button
                    onClick={() => {
                      onDeletePage(contextMenu.id);
                      closeContextMenu();
                    }}
                    className="w-full px-4 py-2 text-left text-sm hover:bg-red-50 text-red-600 flex items-center gap-2"
                  >
                    <Trash2 className="w-4 h-4" />
                    Delete
                  </button>
                )}
              </>
            )}
            {contextMenu.type === 'section' && onDeleteSection && (
              <button
                onClick={() => {
                  onDeleteSection(contextMenu.id);
                  closeContextMenu();
                }}
                className="w-full px-4 py-2 text-left text-sm hover:bg-red-50 text-red-600 flex items-center gap-2"
              >
                <Trash2 className="w-4 h-4" />
                Delete Section
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
