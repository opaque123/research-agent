import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Download,
  FileText,
  Folder,
  Loader2,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Upload,
} from 'lucide-react';
import { ChangeEvent, FormEvent, ReactNode, useEffect, useMemo, useState } from 'react';
import {
  analyzeDocument,
  createProject,
  exportMarkdownUrl,
  listCards,
  listDocuments,
  listProjects,
  updateCard,
  uploadDocument,
} from './api';
import type { CardPatch } from './state';
import type { DocumentItem, Evidence, Project, ResearchCard } from './types';

type CardDraft = {
  title: string;
  research_question: string;
  methods: string;
  data_materials: string;
  key_findings: { text: string; evidences: Evidence[] }[];
  limitations: string;
  quotable_points: string;
  keywords: string;
  personal_notes: string;
};

const emptyProject = { name: '', description: '' };

function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [cards, setCards] = useState<ResearchCard[]>([]);
  const [activeCardId, setActiveCardId] = useState<number | null>(null);
  const [projectForm, setProjectForm] = useState(emptyProject);
  const [busy, setBusy] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const selectedProject = useMemo(
    () => projects.find((project) => project.id === selectedProjectId) ?? null,
    [projects, selectedProjectId],
  );
  const activeCard = useMemo(
    () => cards.find((card) => card.id === activeCardId) ?? cards[0] ?? null,
    [cards, activeCardId],
  );

  useEffect(() => {
    void hydrateProjects();
  }, []);

  useEffect(() => {
    if (selectedProjectId) {
      void refreshProject(selectedProjectId);
    } else {
      setDocuments([]);
      setCards([]);
      setActiveCardId(null);
    }
  }, [selectedProjectId]);

  async function hydrateProjects() {
    try {
      setError('');
      const loaded = await listProjects();
      setProjects(loaded);
      setSelectedProjectId((current) => current ?? loaded[0]?.id ?? null);
    } catch (err) {
      setError(readError(err));
    }
  }

  async function refreshProject(projectId = selectedProjectId) {
    if (!projectId) return;
    try {
      setError('');
      const [nextDocuments, nextCards] = await Promise.all([listDocuments(projectId), listCards(projectId)]);
      setDocuments(nextDocuments);
      setCards(nextCards);
      setActiveCardId((current) => {
        if (current && nextCards.some((card) => card.id === current)) return current;
        return nextCards[0]?.id ?? null;
      });
    } catch (err) {
      setError(readError(err));
    }
  }

  async function handleCreateProject(event: FormEvent) {
    event.preventDefault();
    const name = projectForm.name.trim();
    if (!name) return;
    setBusy('project');
    try {
      const project = await createProject(name, projectForm.description);
      setProjects((items) => [project, ...items]);
      setProjectForm(emptyProject);
      setSelectedProjectId(project.id);
      setNotice('项目已创建。');
    } catch (err) {
      setError(readError(err));
    } finally {
      setBusy('');
    }
  }

  async function handleUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file || !selectedProjectId) return;

    setBusy('upload');
    try {
      const document = await uploadDocument(selectedProjectId, file);
      await refreshProject(selectedProjectId);
      setNotice(document.status === 'failed' ? '文件已保存，但解析失败。' : '文件已上传并解析。');
    } catch (err) {
      setError(readError(err));
    } finally {
      setBusy('');
    }
  }

  async function handleAnalyze(document: DocumentItem) {
    const hasCard = cards.some((card) => card.document_id === document.id);
    const overwrite = hasCard && window.confirm('重新分析会覆盖 AI 字段，但不会删除原文件。确认重跑吗？');
    if (hasCard && !overwrite) return;

    setBusy(`analyze-${document.id}`);
    try {
      const card = await analyzeDocument(document.id, overwrite);
      await refreshProject(document.project_id);
      setActiveCardId(card.id);
      setNotice('科研卡片已生成。');
    } catch (err) {
      setError(readError(err));
    } finally {
      setBusy('');
    }
  }

  async function handleSave(cardId: number, draft: CardDraft) {
    const patch: CardPatch = {
      title: draft.title,
      research_question: draft.research_question,
      methods: draft.methods,
      data_materials: draft.data_materials,
      key_findings: draft.key_findings.filter((finding) => finding.text.trim()),
      limitations: draft.limitations,
      quotable_points: linesToList(draft.quotable_points),
      keywords: draft.keywords
        .split(/[,，]/)
        .map((keyword) => keyword.trim())
        .filter(Boolean),
      personal_notes: draft.personal_notes,
    };

    setBusy('save');
    try {
      const card = await updateCard(cardId, patch);
      setCards((items) => items.map((item) => (item.id === card.id ? card : item)));
      setActiveCardId(card.id);
      setNotice('卡片已保存。');
    } catch (err) {
      setError(readError(err));
    } finally {
      setBusy('');
    }
  }

  return (
    <main className="workspace">
      <section className="sidebar" aria-label="项目">
        <div className="brand">
          <BookOpen size={24} />
          <div>
            <h1>科研资料整理智能体</h1>
            <p>本地项目工作台</p>
          </div>
        </div>

        <form className="project-form" onSubmit={handleCreateProject}>
          <input
            value={projectForm.name}
            onChange={(event) => setProjectForm((form) => ({ ...form, name: event.target.value }))}
            placeholder="新项目/主题"
          />
          <textarea
            value={projectForm.description}
            onChange={(event) => setProjectForm((form) => ({ ...form, description: event.target.value }))}
            placeholder="简短描述"
            rows={3}
          />
          <button type="submit" disabled={busy === 'project' || !projectForm.name.trim()}>
            <Plus size={16} />
            创建
          </button>
        </form>

        <div className="section-title">项目</div>
        <div className="project-list">
          {projects.map((project) => (
            <button
              className={`project-item ${project.id === selectedProjectId ? 'active' : ''}`}
              key={project.id}
              onClick={() => setSelectedProjectId(project.id)}
            >
              <Folder size={17} />
              <span>{project.name}</span>
            </button>
          ))}
          {!projects.length && <p className="empty">创建第一个主题后开始上传资料。</p>}
        </div>
      </section>

      <section className="content" aria-label="资料和卡片">
        <header className="topbar">
          <div>
            <h2>{selectedProject?.name ?? '选择或创建项目'}</h2>
            <p>{selectedProject?.description || 'PDF 与 Word 资料会被整理成可编辑科研卡片。'}</p>
          </div>
          <div className="toolbar">
            <label className={`icon-button ${!selectedProjectId || busy === 'upload' ? 'disabled' : ''}`}>
              {busy === 'upload' ? <Loader2 className="spin" size={17} /> : <Upload size={17} />}
              上传
              <input
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                disabled={!selectedProjectId || busy === 'upload'}
                onChange={handleUpload}
              />
            </label>
            <button className="icon-button" onClick={() => void refreshProject()} disabled={!selectedProjectId}>
              <RefreshCw size={17} />
              刷新
            </button>
            <a
              className={`icon-button ${!selectedProjectId ? 'disabled' : ''}`}
              href={selectedProjectId ? exportMarkdownUrl(selectedProjectId) : '#'}
            >
              <Download size={17} />
              导出
            </a>
          </div>
        </header>

        {(notice || error) && (
          <div className={`notice ${error ? 'error' : ''}`}>
            {error ? <AlertCircle size={17} /> : <CheckCircle2 size={17} />}
            <span>{error || notice}</span>
            <button
              onClick={() => {
                setNotice('');
                setError('');
              }}
            >
              关闭
            </button>
          </div>
        )}

        <div className="main-grid">
          <section className="panel documents-panel">
            <div className="panel-heading">
              <h3>资料</h3>
              <span>{documents.length} 个文件</span>
            </div>
            <div className="documents">
              {documents.map((document) => (
                <article className="document-row" key={document.id}>
                  <div className="document-main">
                    <FileText size={18} />
                    <div>
                      <strong>{document.filename}</strong>
                      <p>{document.status_message || statusText(document.status)}</p>
                    </div>
                  </div>
                  <div className="row-actions">
                    <span className={`status ${document.status}`}>{statusText(document.status)}</span>
                    <button
                      title="生成或重跑科研卡片"
                      onClick={() => void handleAnalyze(document)}
                      disabled={
                        document.status === 'failed' ||
                        document.status === 'parsing' ||
                        busy === `analyze-${document.id}`
                      }
                    >
                      {busy === `analyze-${document.id}` ? <Loader2 className="spin" size={16} /> : <Sparkles size={16} />}
                    </button>
                  </div>
                </article>
              ))}
              {!documents.length && <p className="empty">上传 PDF 或 Word 后会出现在这里。</p>}
            </div>
          </section>

          <section className="panel cards-panel">
            <div className="panel-heading">
              <h3>卡片</h3>
              <span>{cards.length} 张</span>
            </div>
            <div className="cards">
              {cards.map((card) => (
                <button
                  className={`card-row ${card.id === activeCard?.id ? 'active' : ''}`}
                  key={card.id}
                  onClick={() => setActiveCardId(card.id)}
                >
                  <strong>{card.title}</strong>
                  <span>{card.document?.filename}</span>
                  <small>{card.keywords.slice(0, 3).join(' / ') || '暂无关键词'}</small>
                </button>
              ))}
              {!cards.length && <p className="empty">点击资料右侧的整理按钮生成卡片。</p>}
            </div>
          </section>
        </div>
      </section>

      <CardEditor card={activeCard} saving={busy === 'save'} onSave={handleSave} />
    </main>
  );
}

function CardEditor({
  card,
  saving,
  onSave,
}: {
  card: ResearchCard | null;
  saving: boolean;
  onSave: (cardId: number, draft: CardDraft) => Promise<void>;
}) {
  const [draft, setDraft] = useState<CardDraft | null>(null);

  useEffect(() => {
    setDraft(card ? cardToDraft(card) : null);
  }, [card]);

  if (!card || !draft) {
    return (
      <aside className="detail" aria-label="卡片详情">
        <div className="empty-detail">
          <FileText size={28} />
          <h2>暂无卡片</h2>
          <p>上传资料并生成整理结果后，卡片详情会显示在这里。</p>
        </div>
      </aside>
    );
  }

  return (
    <aside className="detail" aria-label="卡片详情">
      <div className="detail-header">
        <div>
          <p>{card.document?.filename ?? `资料 ${card.document_id}`}</p>
          <h2>{draft.title}</h2>
        </div>
        <button className="save-button" onClick={() => void onSave(card.id, draft)} disabled={saving}>
          {saving ? <Loader2 className="spin" size={17} /> : <Save size={17} />}
          保存
        </button>
      </div>

      <div className="editor">
        <Field label="标题">
          <input value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} />
        </Field>
        <Field label="研究问题">
          <textarea
            rows={3}
            value={draft.research_question}
            onChange={(event) => setDraft({ ...draft, research_question: event.target.value })}
          />
        </Field>
        <Field label="方法">
          <textarea
            rows={3}
            value={draft.methods}
            onChange={(event) => setDraft({ ...draft, methods: event.target.value })}
          />
        </Field>
        <Field label="数据/材料">
          <textarea
            rows={3}
            value={draft.data_materials}
            onChange={(event) => setDraft({ ...draft, data_materials: event.target.value })}
          />
        </Field>
        <Field label="关键发现">
          <div className="findings-editor">
            {draft.key_findings.map((finding, index) => (
              <div className="finding-editor" key={`${index}-${finding.evidences[0]?.locator_value ?? 'new'}`}>
                <textarea
                  rows={3}
                  value={finding.text}
                  onChange={(event) => {
                    const next = [...draft.key_findings];
                    next[index] = { ...finding, text: event.target.value };
                    setDraft({ ...draft, key_findings: next });
                  }}
                />
                <EvidenceList evidences={finding.evidences} />
              </div>
            ))}
            <button
              type="button"
              className="ghost-button"
              onClick={() =>
                setDraft({
                  ...draft,
                  key_findings: [
                    ...draft.key_findings,
                    { text: '', evidences: [{ locator_type: 'file', locator_value: card.document?.filename ?? '', quote: '' }] },
                  ],
                })
              }
            >
              <Plus size={15} />
              添加发现
            </button>
          </div>
        </Field>
        <Field label="局限">
          <textarea
            rows={3}
            value={draft.limitations}
            onChange={(event) => setDraft({ ...draft, limitations: event.target.value })}
          />
        </Field>
        <Field label="可引用观点">
          <textarea
            rows={4}
            value={draft.quotable_points}
            onChange={(event) => setDraft({ ...draft, quotable_points: event.target.value })}
          />
        </Field>
        <Field label="关键词">
          <input value={draft.keywords} onChange={(event) => setDraft({ ...draft, keywords: event.target.value })} />
        </Field>
        <Field label="个人备注">
          <textarea
            rows={5}
            value={draft.personal_notes}
            onChange={(event) => setDraft({ ...draft, personal_notes: event.target.value })}
          />
        </Field>
      </div>
    </aside>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}

function EvidenceList({ evidences }: { evidences: Evidence[] }) {
  return (
    <div className="evidence-list">
      {evidences.map((evidence, index) => (
        <div className="evidence" key={`${evidence.locator_type}-${evidence.locator_value}-${index}`}>
          <span>{evidenceLabel(evidence)}</span>
          {evidence.quote && <p>{evidence.quote}</p>}
        </div>
      ))}
    </div>
  );
}

function cardToDraft(card: ResearchCard): CardDraft {
  return {
    title: card.title,
    research_question: card.research_question,
    methods: card.methods,
    data_materials: card.data_materials,
    key_findings: card.key_findings.map((finding) => ({
      text: finding.text,
      evidences: finding.evidences,
    })),
    limitations: card.limitations,
    quotable_points: card.quotable_points.join('\n'),
    keywords: card.keywords.join(', '),
    personal_notes: card.personal_notes,
  };
}

function linesToList(value: string) {
  return value
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
}

function evidenceLabel(evidence: Evidence) {
  if (evidence.locator_type === 'page') return `页码 ${evidence.locator_value}`;
  if (evidence.locator_type === 'paragraph') return `段落 ${evidence.locator_value}`;
  return evidence.locator_value || '文件级出处';
}

function statusText(status: string) {
  const labels: Record<string, string> = {
    parsing: '解析中',
    ready: '待整理',
    analyzing: '整理中',
    complete: '完成',
    failed: '失败',
  };
  return labels[status] ?? status;
}

function readError(err: unknown) {
  if (err instanceof Error) return err.message;
  return '操作失败，请稍后重试。';
}

export default App;
