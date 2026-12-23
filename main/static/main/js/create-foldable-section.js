// =============================================================================
// create-foldable-section.js — сворачиваемая секция: заголовок + note + тело.
//
// Чистый UI-примитив, о редакторах ничего не знает:
//   resolve()  — найти/создать скорлупу <details>, вернуть wrap;
//   render()   — наполнить секцию блоками (form/table/relations/custom),
//                блоки рендерятся вертикально, по порядку;
//   noteSlot() — слот в заголовке для приписок (счётчики, предупреждения).
//
// Опции блоков уходят в существующие рендереры как есть — схемы не меняются.
// =============================================================================
window.createFoldableSection = (function () {
    'use strict';

    // Скорлупа: найти в DOM по [data-section="key"] или создать в container.
    function resolve(form, container, key, title) {
        let section = form.querySelector(`[data-section="${key}"]`);

        if (!section && container) {
            section = document.createElement('details');
            section.open = true;
            section.className = 'foldable-section';
            section.dataset.section = key;
            section.innerHTML = `
                <summary class="foldable-section-header">
                    <span data-section-title></span>
                    <span data-section-note class="section-title-note"></span>
                </summary>
                <div class="foldable-section-body">
                    <div data-section-wrap></div>
                </div>
            `;
            container.appendChild(section);
        }
        if (!section) return null;

        const titleEl = section.querySelector('[data-section-title]');
        const wrapEl  = section.querySelector('[data-section-wrap]');
        if (titleEl) titleEl.textContent = title;
        return wrapEl;
    }

    // Слот внутри [data-section-note]: get-or-create по имени.
    // Каждая фича пишет только в свой слот и не затирает соседей.
    function noteSlot(sectionEl, name) {
        const noteEl = sectionEl && sectionEl.querySelector('[data-section-note]');
        if (!noteEl) return null;
        let slot = noteEl.querySelector(`[data-note-slot="${name}"]`);
        if (!slot) {
            slot = document.createElement('span');
            slot.dataset.noteSlot = name;
            noteEl.appendChild(slot);
        }
        return slot;
    }

    // Диспетчер блоков: kind → рендерер.
    const BLOCK_RENDERERS = {
        form:      (el, opts) => window.createForm.render({ ...opts, container: el }),
        table:     (el, opts) => window.createTable.render({ ...opts, container: el }),
        relations: (el, opts) => window.createRelationsTable.render({ ...opts, container: el }),
        custom:    (el, opts) => opts.render && opts.render(el),
    };

    // Секция с содержимым. open (boolean) — форсировать раскрытие/сворачивание,
    // иначе состояние не трогаем. Возвращает <details> (для note-слотов).
    function render({ form, container, key, title, blocks = [], open }) {
        const wrap = resolve(form, container, key, title);
        if (!wrap) return null;
        const sectionEl = wrap.closest('details');

        wrap.replaceChildren();
        for (const { kind, ...opts } of blocks) {
            const blockEl = document.createElement('div');
            blockEl.className = 'section-block';
            wrap.appendChild(blockEl);
            const renderBlock = BLOCK_RENDERERS[kind];
            if (renderBlock) renderBlock(blockEl, opts);
            else console.warn(`createFoldableSection: неизвестный kind «${kind}»`);
        }

        if (typeof open === 'boolean' && sectionEl) sectionEl.open = open;
        return sectionEl;
    }

    return { resolve, render, noteSlot };
})();