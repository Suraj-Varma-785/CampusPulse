/**
 * CampusPulse - Gemini AI Frontend Assistant Integration
 * 
 * Handles Event FAQ Assistant Q&A, Natural Language Search parsing,
 * and AI-assisted event creation fields population.
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Event FAQ Assistant Chat
    const faqForm = document.getElementById('ai-faq-form');
    if (faqForm) {
        faqForm.addEventListener('submit', async function (e) {
            e.preventDefault();
            const input = document.getElementById('ai-faq-input');
            const chatLog = document.getElementById('ai-chat-log');
            const eventId = parseInt(faqForm.getAttribute('data-event-id'));

            const question = input ? input.value.trim() : '';
            if (!question) return;

            // Append student message
            appendChatMessage(chatLog, 'user', question);
            input.value = '';

            // Append typing placeholder
            const placeholderId = 'typing-' + Date.now();
            appendTypingIndicator(chatLog, placeholderId);

            try {
                const res = await fetch(`${window.CP_BASE_URL}/api/ai-faq-assistant.php`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': window.CP_CSRF_TOKEN
                    },
                    body: JSON.stringify({
                        event_id: eventId,
                        question: question
                    })
                });

                const data = await res.json();
                removeTypingIndicator(placeholderId);

                if (data.success) {
                    appendChatMessage(chatLog, 'assistant', data.answer);
                } else {
                    const fallbackMsg = data.configured === false
                        ? 'AI FAQ Assistant is currently offline because Gemini API credentials are not configured. Please check the official FAQs above or contact the organizer.'
                        : (data.error || 'Sorry, I could not process your query at this time.');
                    appendChatMessage(chatLog, 'assistant', fallbackMsg, true);
                }
            } catch (err) {
                removeTypingIndicator(placeholderId);
                appendChatMessage(chatLog, 'assistant', 'Network error connecting to the assistant.', true);
            }
        });
    }

    // 2. Natural Language Search
    const nlSearchBtn = document.getElementById('btn-nl-search');
    if (nlSearchBtn) {
        nlSearchBtn.addEventListener('click', async function () {
            const queryInput = document.getElementById('nl-search-input');
            const query = queryInput ? queryInput.value.trim() : '';
            if (!query) {
                showToast('Please enter a natural language search query (e.g. "Find hackathons next weekend")', 'info');
                return;
            }

            nlSearchBtn.disabled = true;
            nlSearchBtn.textContent = 'Analyzing...';

            try {
                const res = await fetch(`${window.CP_BASE_URL}/api/ai-nl-search.php`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': window.CP_CSRF_TOKEN
                    },
                    body: JSON.stringify({ query: query })
                });

                const data = await res.json();
                nlSearchBtn.disabled = false;
                nlSearchBtn.textContent = 'AI Search';

                if (data.success && data.filters) {
                    const f = data.filters;
                    const searchForm = document.getElementById('event-filter-form');
                    if (searchForm) {
                        if (f.category) {
                            const catSelect = searchForm.querySelector('select[name="category"]');
                            if (catSelect) catSelect.value = f.category;
                        }
                        if (f.keywords) {
                            const kwInput = searchForm.querySelector('input[name="q"]');
                            if (kwInput) kwInput.value = f.keywords;
                        }
                        if (f.date_filter) {
                            const dateSelect = searchForm.querySelector('select[name="date_filter"]');
                            if (dateSelect) dateSelect.value = f.date_filter;
                        }
                        showToast(`Parsed search: "${f.keywords || 'All'}" in ${f.category || 'all categories'}`, 'info');
                        searchForm.submit();
                    }
                } else {
                    showToast(data.error || 'Could not parse query with AI. Using standard search.', 'warning');
                    // Fallback to standard keyword submit
                    window.location.href = `${window.CP_BASE_URL}/events.php?q=${encodeURIComponent(query)}`;
                }
            } catch (err) {
                nlSearchBtn.disabled = false;
                nlSearchBtn.textContent = 'AI Search';
                showToast('Network error with AI search.', 'error');
            }
        });
    }

    // 3. AI-Assisted Event Creation
    const aiSuggestBtn = document.getElementById('btn-ai-suggest-event');
    if (aiSuggestBtn) {
        aiSuggestBtn.addEventListener('click', async function () {
            const ideaInput = document.getElementById('ai-idea-input');
            const idea = ideaInput ? ideaInput.value.trim() : '';

            if (!idea) {
                showToast('Please enter a brief event concept first.', 'warning');
                return;
            }

            aiSuggestBtn.disabled = true;
            aiSuggestBtn.innerHTML = 'Generating Suggestions...';

            try {
                const res = await fetch(`${window.CP_BASE_URL}/api/ai-event-suggest.php`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': window.CP_CSRF_TOKEN
                    },
                    body: JSON.stringify({ idea: idea })
                });

                const data = await res.json();
                aiSuggestBtn.disabled = false;
                aiSuggestBtn.innerHTML = '✨ Suggest Details with Gemini AI';

                if (data.success && data.suggestion) {
                    const s = data.suggestion;
                    setInputValue('event-title', s.title);
                    setInputValue('event-summary', s.summary);
                    setInputValue('event-description', s.description);
                    setInputValue('event-eligibility', s.eligibility);
                    setInputValue('event-required-materials', s.required_materials);
                    setInputValue('event-tags', s.tags);
                    if (s.suggested_capacity) setInputValue('event-capacity', s.suggested_capacity);
                    if (s.category_slug) setSelectValue('event-category', s.category_slug);

                    showToast('AI suggestions populated! Review and edit each field before saving.', 'success');
                } else {
                    showToast(data.error || 'Gemini AI suggestion could not be generated. Please fill in fields manually.', 'error');
                }
            } catch (err) {
                aiSuggestBtn.disabled = false;
                aiSuggestBtn.innerHTML = '✨ Suggest Details with Gemini AI';
                showToast('Network error while requesting AI suggestions.', 'error');
            }
        });
    }
});

function setInputValue(id, val) {
    const el = document.getElementById(id);
    if (el && val) el.value = val;
}

function setSelectValue(id, val) {
    const el = document.getElementById(id);
    if (!el || !val) return;
    for (let opt of el.options) {
        if (opt.value.toLowerCase() === val.toLowerCase() || opt.getAttribute('data-slug') === val) {
            el.value = opt.value;
            break;
        }
    }
}

function appendChatMessage(container, role, text, isMuted = false) {
    if (!container) return;
    const msg = document.createElement('div');
    msg.style.marginBottom = '1rem';
    msg.style.display = 'flex';
    msg.style.flexDirection = 'column';
    msg.style.alignItems = (role === 'user') ? 'flex-end' : 'flex-start';

    const bubble = document.createElement('div');
    bubble.style.maxWidth = '82%';
    bubble.style.padding = '0.75rem 1rem';
    bubble.style.borderRadius = '12px';
    bubble.style.fontSize = '0.9rem';
    bubble.style.lineHeight = '1.5';

    if (role === 'user') {
        bubble.style.background = '#4f46e5';
        bubble.style.color = '#ffffff';
        bubble.style.borderBottomRightRadius = '2px';
    } else {
        bubble.style.background = isMuted ? '#fef3c7' : '#f1f5f9';
        bubble.style.color = isMuted ? '#92400e' : '#0f172a';
        bubble.style.border = isMuted ? '1px solid #fde68a' : '1px solid #e2e8f0';
        bubble.style.borderBottomLeftRadius = '2px';
    }

    bubble.textContent = text;
    msg.appendChild(bubble);
    container.appendChild(msg);
    container.scrollTop = container.scrollHeight;
}

function appendTypingIndicator(container, id) {
    if (!container) return;
    const typing = document.createElement('div');
    typing.id = id;
    typing.style.marginBottom = '1rem';
    typing.innerHTML = `
        <div style="display:inline-flex;align-items:center;gap:0.4rem;background:#f1f5f9;border:1px solid #e2e8f0;padding:0.6rem 0.9rem;border-radius:12px;font-size:0.825rem;color:#64748b;">
            <span style="display:inline-block;animation:pulse 1s infinite;">●</span>
            <span style="display:inline-block;animation:pulse 1s infinite 0.2s;">●</span>
            <span style="display:inline-block;animation:pulse 1s infinite 0.4s;">●</span>
            <span style="margin-left:0.3rem;">Thinking...</span>
        </div>
    `;
    container.appendChild(typing);
    container.scrollTop = container.scrollHeight;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}
