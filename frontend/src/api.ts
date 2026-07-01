import type { CardPatch } from './state';
import type { DocumentItem, Project, ResearchCard } from './types';

export const API_BASE =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || '';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      detail = await response.text();
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function listProjects() {
  return request<Project[]>('/api/projects');
}

export function createProject(name: string, description: string) {
  return request<Project>('/api/projects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description }),
  });
}

export function listDocuments(projectId: number) {
  return request<DocumentItem[]>(`/api/projects/${projectId}/documents`);
}

export function uploadDocument(projectId: number, file: File) {
  const body = new FormData();
  body.append('file', file);
  return request<DocumentItem>(`/api/projects/${projectId}/documents`, {
    method: 'POST',
    body,
  });
}

export function analyzeDocument(documentId: number, overwrite = false) {
  return request<ResearchCard>(`/api/documents/${documentId}/analyze?overwrite=${overwrite}`, {
    method: 'POST',
  });
}

export function listCards(projectId: number) {
  return request<ResearchCard[]>(`/api/projects/${projectId}/cards`);
}

export function getCard(cardId: number) {
  return request<ResearchCard>(`/api/cards/${cardId}`);
}

export function updateCard(cardId: number, patch: CardPatch) {
  return request<ResearchCard>(`/api/cards/${cardId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
}

export function exportMarkdownUrl(projectId: number) {
  return `${API_BASE}/api/projects/${projectId}/export.md`;
}
