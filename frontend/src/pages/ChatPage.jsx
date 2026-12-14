import React, { useEffect, useRef, useState } from 'react';
import {
  BookOpen,
  Bot,
  Loader2,
  MessageSquarePlus,
  Send,
  Trash2,
  User,
} from 'lucide-react';
import { chatApi, documentsApi, getErrorMessage } from '../services/api';
import LoadingSpinner from '../components/LoadingSpinner';
import ErrorBanner from '../components/ErrorBanner';

export default function ChatPage() {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const bottomRef = useRef(null);

  const activeConversation = conversations.find((c) => c.id === activeConvId) || null;
  const messages = activeConversation?.messages || [];

  const loadData = async () => {
    try {
      const [histRes, docsRes] = await Promise.all([chatApi.history(), documentsApi.list()]);
      const convs = histRes.data.conversations || [];
      setConversations(convs);
      setDocuments(docsRes.data.documents || []);
      if (convs.length && !activeConvId) {
        setActiveConvId(convs[0].id);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load chat workspace.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, sending]);

  const toggleDocFilter = (docId) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  const handleSend = async (e) => {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || sending) return;

    setError('');
    setSending(true);
    setQuestion('');

    try {
      const res = await chatApi.ask({
        question: trimmed,
        conversation_id: activeConvId,
        document_ids: selectedDocIds.length ? selectedDocIds : null,
      });

      const data = res.data;
      setConversations((prev) => {
        const exists = prev.some((c) => c.id === data.conversation_id);
        if (!exists) {
          const newConv = {
            id: data.conversation_id,
            title: data.title,
            created_at: data.user_message.created_at,
            updated_at: data.assistant_message.created_at,
            messages: [data.user_message, data.assistant_message],
          };
          return [newConv, ...prev];
        }
        return prev.map((c) =>
          c.id === data.conversation_id
            ? {
                ...c,
                updated_at: data.assistant_message.created_at,
                messages: [...c.messages, data.user_message, data.assistant_message],
              }
            : c
        );
      });
      setActiveConvId(data.conversation_id);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to generate answer.'));
      setQuestion(trimmed);
    } finally {
      setSending(false);
    }
  };

  const handleDeleteConv = async (convId, e) => {
    e.stopPropagation();
    try {
      await chatApi.removeConversation(convId);
      setConversations((prev) => prev.filter((c) => c.id !== convId));
      if (activeConvId === convId) {
        setActiveConvId(null);
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to delete conversation.'));
    }
  };

  if (loading) return <LoadingSpinner label="Loading conversations..." />;

  return (
    <div className="mx-auto flex h-[calc(100vh-8rem)] max-w-7xl flex-col gap-4 lg:flex-row">
      {/* Left Conversations Panel */}
      <aside className="flex w-full shrink-0 flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:w-72">
        <div className="border-b border-slate-200 p-3.5">
          <button
            type="button"
            onClick={() => setActiveConvId(null)}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Conversation
          </button>
        </div>

        <div className="flex-1 space-y-1 overflow-y-auto p-2.5">
          {conversations.length === 0 ? (
            <p className="px-3 py-6 text-center text-xs text-slate-400">
              No saved chats yet. Ask a question to begin.
            </p>
          ) : (
            conversations.map((conv) => (
              <div
                key={conv.id}
                onClick={() => setActiveConvId(conv.id)}
                className={`group flex cursor-pointer items-center justify-between rounded-xl px-3 py-2.5 text-sm transition ${
                  activeConvId === conv.id
                    ? 'bg-indigo-50 font-semibold text-indigo-700'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <span className="truncate pr-2">{conv.title}</span>
                <button
                  type="button"
                  onClick={(e) => handleDeleteConv(conv.id, e)}
                  className="rounded p-1 text-slate-400 opacity-0 transition hover:bg-rose-50 hover:text-rose-600 group-hover:opacity-100"
                  aria-label="Delete conversation"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </aside>

      {/* Main Chat Area */}
      <section className="flex min-w-0 flex-1 flex-col rounded-2xl border border-slate-200 bg-white shadow-sm">
        {/* Document Scope Bar */}
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 px-4 py-3">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Scope:
          </span>
          {documents.length === 0 ? (
            <span className="text-xs text-amber-600">No documents indexed yet</span>
          ) : (
            <>
              <button
                type="button"
                onClick={() => setSelectedDocIds([])}
                className={`rounded-full px-2.5 py-1 text-xs font-medium transition ${
                  selectedDocIds.length === 0
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                All Documents ({documents.length})
              </button>
              {documents.map((doc) => {
                const active = selectedDocIds.includes(doc.id);
                return (
                  <button
                    key={doc.id}
                    type="button"
                    onClick={() => toggleDocFilter(doc.id)}
                    className={`max-w-[180px] truncate rounded-full px-2.5 py-1 text-xs font-medium transition ${
                      active
                        ? 'bg-indigo-100 text-indigo-700 ring-1 ring-indigo-300'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                    title={doc.filename}
                  >
                    {doc.filename}
                  </button>
                );
              })}
            </>
          )}
        </div>

        {/* Messages Thread */}
        <div className="flex-1 space-y-5 overflow-y-auto p-4 sm:p-6">
          <ErrorBanner message={error} onDismiss={() => setError('')} />

          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                <Bot className="h-7 w-7" />
              </div>
              <h3 className="mt-4 text-lg font-semibold text-slate-900">Ask your documents anything</h3>
              <p className="mt-1 max-w-md text-sm text-slate-500">
                Answers are grounded in your uploaded PDF, DOCX, and TXT files with page-level citations.
              </p>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === 'user';
              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                >
                  {!isUser && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      isUser
                        ? 'bg-indigo-600 text-white'
                        : 'border border-slate-200 bg-slate-50 text-slate-800'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{msg.content}</p>

                    {!isUser && msg.sources?.length > 0 && (
                      <div className="mt-3 border-t border-slate-200 pt-2.5">
                        <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                          <BookOpen className="h-3.5 w-3.5 text-indigo-600" />
                          Sources ({msg.sources.length})
                        </p>
                        <div className="space-y-1.5">
                          {msg.sources.map((src, i) => (
                            <div
                              key={`${src.document_id}-${src.chunk_index}-${i}`}
                              className="rounded-lg border border-slate-200 bg-white p-2 text-xs"
                            >
                              <div className="flex items-center justify-between font-medium text-slate-800">
                                <span className="truncate">
                                  {src.document_name} &middot; Page {src.page_number}
                                </span>
                                <span className="ml-2 shrink-0 text-[11px] text-indigo-600">
                                  Score: {src.score}
                                </span>
                              </div>
                              <p className="mt-1 line-clamp-2 text-slate-500">{src.snippet}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {isUser && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              );
            })
          )}

          {sending && (
            <div className="flex items-center gap-3 text-sm text-slate-500">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white">
                <Loader2 className="h-4 w-4 animate-spin" />
              </div>
              <span>Searching FAISS index and synthesizing grounded response...</span>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input Form */}
        <form onSubmit={handleSend} className="border-t border-slate-200 p-3.5">
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question about your uploaded documents..."
              className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
            <button
              type="submit"
              disabled={sending || !question.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">Ask</span>
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
