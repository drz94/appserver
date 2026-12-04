/**
 * Универсальный менеджер модальных окон и уведомлений (window.createModal).
 * Использует нативный <dialog> и стили .modal / .modal-body / .modal-actions из main.css.
 *
 * Методы:
 *   1. await window.createModal.alert('Сохранено успешно!', 'Готово');
 *   2. const ok = await window.createModal.confirm('Удалить запись?', 'Подтверждение');
 *   3. const values = await window.createModal.form({
 *          title: 'Создание прибора',
 *          fields: schemaArray,
 *          sources: sourcesMap,
 *          filterField: (f) => f.target !== 'PassportTemplate',
 *          submitText: 'Создать',
 *      }); // Вернёт объект values или null, если нажали «Отмена»
 */
(function (global) {
    'use strict';

    // =======================================================================
    // Shell: базовый <dialog class="modal">
    // =======================================================================
    function createDialogShell(titleText, maxWidth = '650px') {
        const dialog = document.createElement('dialog');
        dialog.className = 'modal';
        dialog.style.maxWidth = maxWidth;

        const h2 = document.createElement('h2');
        h2.textContent = titleText;
        dialog.appendChild(h2);

        const body = document.createElement('div');
        body.className = 'modal-body';
        dialog.appendChild(body);

        const actions = document.createElement('div');
        actions.className = 'modal-actions';
        dialog.appendChild(actions);

        document.body.appendChild(dialog);

        const cleanup = () => {
            if (dialog.open) dialog.close();
            dialog.remove();
        };

        return { dialog, body, actions, cleanup };
    }

    // =======================================================================
    // 1. Стилизованный ALERT
    // =======================================================================
    function showAlert(message, title = 'Уведомление') {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '440px');

            const p = document.createElement('p');
            p.style.lineHeight = '1.5';
            p.style.fontSize   = 'var(--font-size-common)';
            p.textContent = message;
            body.appendChild(p);

            const okBtn = document.createElement('button');
            okBtn.type = 'button';
            okBtn.className = 'btn';
            okBtn.textContent = 'ОК';
            actions.appendChild(okBtn);

            const finish = () => {
                cleanup();
                resolve();
            };

            okBtn.addEventListener('click', finish);
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish();
            });

            dialog.showModal();
            okBtn.focus();
        });
    }

    // =======================================================================
    // 2. Стилизованный CONFIRM
    // =======================================================================
    function showConfirm(
        message,
        title      = 'Подтверждение',
        okText     = 'Да',
        cancelText = 'Отмена'
    ) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '460px');

            const p = document.createElement('p');
            p.style.lineHeight = '1.5';
            p.style.fontSize   = 'var(--font-size-common)';
            p.style.whiteSpace = 'pre-line';   // \n в сообщении = новая строка
            p.textContent = message;
            body.appendChild(p);

            const okBtn = document.createElement('button');
            okBtn.type = 'button';
            okBtn.className = 'btn';
            okBtn.textContent = okText;

            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'btn';
            cancelBtn.textContent = cancelText;

            actions.appendChild(okBtn);
            actions.appendChild(cancelBtn);

            const finish = (result) => {
                cleanup();
                resolve(result);
            };

            okBtn.addEventListener('click', () => finish(true));
            cancelBtn.addEventListener('click', () => finish(false));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(false);
            });

            dialog.showModal();
            cancelBtn.focus();
        });
    }

    // Скелет confirm с тремя кнопками: сначала discard, затем save, в конце cancel (Esc).
    // Результат — строка 'save' | 'discard' | 'cancel'. Тексты кнопок — параметры.
    function showConfirm3Btn(
        message,
        title       = 'Подтверждение',
        saveText    = 'Сохранить',
        discardText = 'Не сохранять',
        cancelText  = 'Отмена'
    ) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '460px');

            const p = document.createElement('p');
            p.style.lineHeight = '1.5';
            p.style.fontSize   = 'var(--font-size-common)';
            p.textContent = message;
            body.appendChild(p);

            const finish = (result) => {
                cleanup();
                resolve(result);
            };

            const makeBtn = (text, result) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'btn';
                btn.textContent = text;
                btn.addEventListener('click', () => finish(result));
                actions.appendChild(btn);
                return btn;
            };

            makeBtn(discardText, 'discard');
            makeBtn(saveText,    'save');
            const cancelBtn = makeBtn(cancelText, 'cancel');

            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish('cancel');
            });

            dialog.showModal();
            cancelBtn.focus();
        });
    }

    // «Изменения не сохранены» — общая обвязка для приложений:
    // onSave — функция сохранения приложения (handleSave), вызывается по кнопке «Сохранить».
    // Возвращает false (остаться) или true (продолжить: сохранено/не сохранено).
    async function confirmUnsavedChanges(onSave) {
        const choice = await showConfirm3Btn(
            'Изменения не сохранены. Продолжить?',
            'Изменения не сохранены',
            'Сохранить', 'Не сохранять', 'Отмена'
        );
        if (choice === 'cancel') return false;
        if (choice === 'save')   return Boolean(await onSave());
        return true;
    }

    // =======================================================================
    // 3. Модалка с динамической ФОРМОЙ по схеме полей
    // =======================================================================
    function showForm({
        title         = 'Создание',
        fields        = [],
        sources       = {},
        initialValues = {},
        filterField   = null,
        submitText    = 'Создать',
        cancelText    = 'Отмена',
    }) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '650px');
            const values        = { ...initialValues };
            const visibleFields = filterField ? fields.filter(filterField) : fields;

            const form = document.createElement('form');
            form.noValidate = true;
            body.appendChild(form);

            const submitBtn = document.createElement('button');
            submitBtn.type = 'submit';
            submitBtn.className = 'btn';
            submitBtn.textContent = submitText;

            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'btn';
            cancelBtn.textContent = cancelText;

            actions.appendChild(submitBtn);
            actions.appendChild(cancelBtn);

            const finish = (result) => {
                cleanup();
                resolve(result);
            };

            submitBtn.addEventListener('click', () => form.requestSubmit());

            cancelBtn.addEventListener('click', () => finish(null));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(null);
            });

            form.addEventListener('submit', async (e) => {
                e.preventDefault();

                for (const f of visibleFields) {
                    if (f.required && !String(values[f.key] ?? '').trim()) {
                        await showAlert(
                            `Заполните обязательное поле: «${f.title}»`,
                            'Внимание'
                        );
                        form.querySelector(`[data-field-key="${f.key}"]`)?.focus();
                        return;
                    }
                }

                finish(values);
            });

            // Вся отрисовка полей и каскадная фильтрация списков теперь делаются здесь:
            global.createForm.render({
                container:  form,
                fields:     visibleFields,
                values:     values,
                sources:    sources,
                isEditMode: true,
            });

            dialog.showModal();
        });
    }

    // =======================================================================
    // 4. Модалка выбора файла на сервере (проводник по сетевой папке)
    // =======================================================================
    function showFileBrowser({
        browseUrl,
        initialPath = '',
        title       = 'Обзор',
        extensions  = null,
    }) {
        return new Promise((resolve) => {
            const { dialog, body, actions, cleanup } = createDialogShell(title, '720px');
            dialog.style.width = 'min(720px, 92vw)';

            let startDir = '';
            if (initialPath && initialPath.includes('\\')) {
                startDir = initialPath.substring(0, initialPath.lastIndexOf('\\'));
            }

            // 1. Текущий путь + кнопка uparrow.svg справа внутри поля
            const pathWrap = document.createElement('div');
            pathWrap.className = 'fb-path-wrap';
            pathWrap.innerHTML = `
                <input type="text" class="fb-path-input" readonly>
                <button type="button" class="fb-up-btn" title="Наверх" disabled>
                    <img src="/static/main/img/uparrow.svg" alt="Вверх">
                </button>
            `;
            body.appendChild(pathWrap);

            const pathInput = pathWrap.querySelector('.fb-path-input');
            const upBtn     = pathWrap.querySelector('.fb-up-btn');

            // Верхнее поле: клик по нему открывает список разрешённых корней
            const rootsMenu = document.createElement('div');
            rootsMenu.className = 'fb-roots';
            rootsMenu.hidden = true;
            pathWrap.appendChild(rootsMenu);
            pathInput.placeholder = 'Сетевые папки';
            pathInput.style.cursor = 'pointer';
            pathInput.title = 'Выбрать сетевую папку';

            function toggleRootsMenu() {
                if (!rootsMenu.hidden) {
                    rootsMenu.hidden = true;
                    return;
                }
                const roots = (currentData && currentData.roots) || [];
                rootsMenu.replaceChildren(...roots.map((r) => {
                    const item = document.createElement('div');
                    item.className = 'fb-roots-item';
                    item.textContent = r.path;
                    item.title = r.path;
                    item.addEventListener('click', () => {
                        rootsMenu.hidden = true;
                        loadDir(r.path);
                    });
                    return item;
                }));
                rootsMenu.hidden = !roots.length;
            }

            pathInput.addEventListener('click', toggleRootsMenu);
            const hideRootsOnOutside = (e) => {
                if (!pathWrap.contains(e.target)) rootsMenu.hidden = true;
            };
            document.addEventListener('click', hideRootsOnOutside);
            dialog.addEventListener('close', () => {
                document.removeEventListener('click', hideRootsOnOutside);
            });

            // 2. Поиск по точному шаблону .btn.header-search
            const searchWrap = document.createElement('div');
            searchWrap.className = 'btn header-search fb-search';
            searchWrap.innerHTML = `
                <img src="/static/main/img/search.svg" class="header-search-icon" alt="">
                <input type="text" class="header-search-input" placeholder="Поиск в папке..." autocomplete="off">
                <button type="button" class="header-search-clear" title="Очистить" hidden>×</button>
            `;
            body.appendChild(searchWrap);

            const filterInput = searchWrap.querySelector('.header-search-input');
            const clearBtn    = searchWrap.querySelector('.header-search-clear');

            searchWrap.addEventListener('click', (e) => {
                if (e.target !== clearBtn) filterInput.focus();
            });

            // 3. Белый список папок и файлов
            const listBox = document.createElement('div');
            listBox.className = 'fb-list';
            body.appendChild(listBox);

            // Футер
            const cancelBtn = document.createElement('button');
            cancelBtn.type = 'button';
            cancelBtn.className = 'btn';
            cancelBtn.textContent = 'Отмена';
            actions.appendChild(cancelBtn);

            let currentData = null;

            const finish = (selectedPath) => {
                cleanup();
                resolve(selectedPath);
            };

            cancelBtn.addEventListener('click', () => finish(null));
            dialog.addEventListener('cancel', (e) => {
                e.preventDefault();
                finish(null);
            });

            function makeRow(iconHtml, name, onClick) {
                const item = document.createElement('div');
                item.className = 'fb-row';

                const iconSpan = document.createElement('span');
                iconSpan.className = 'fb-row-icon';
                iconSpan.innerHTML = iconHtml;

                const nameSpan = document.createElement('span');
                nameSpan.className = 'fb-row-name';
                nameSpan.textContent = name;

                item.append(iconSpan, nameSpan);
                item.addEventListener('click', onClick);
                return item;
            }

            function renderList() {
                const q = filterInput.value.trim().toLowerCase();
                clearBtn.hidden = !filterInput.value;

                if (!currentData) return;

                const fragment = document.createDocumentFragment();

                if (currentData.error) {
                    const err = document.createElement('div');
                    err.className = 'fb-error';
                    err.textContent = currentData.error;
                    fragment.appendChild(err);
                    listBox.replaceChildren(fragment);
                    return;
                }

                const folders = (currentData.folders || []).filter(f =>
                    f.name.toLowerCase().includes(q)
                );
                const files = (currentData.files || []).filter(f => {
                    const matchQuery = f.name.toLowerCase().includes(q);
                    if (!matchQuery) return false;
                    if (!Array.isArray(extensions) || !extensions.length) return true;
                    const lower = f.name.toLowerCase();
                    return extensions.some(ext => lower.endsWith(ext.toLowerCase()));
                });

                if (!folders.length && !files.length) {
                    const empty = document.createElement('div');
                    empty.className = 'fb-empty';
                    empty.textContent = 'Пусто';
                    fragment.appendChild(empty);
                    listBox.replaceChildren(fragment);
                    return;
                }

                const folderIcon = '<img src="/static/main/img/folder.svg" alt="">';
                const fileIcon   = '<img src="/static/main/img/file.svg" alt="">';

                folders.forEach(folder => {
                    fragment.appendChild(makeRow(folderIcon, folder.name, () => loadDir(folder.path)));
                });

                files.forEach(file => {
                    fragment.appendChild(makeRow(fileIcon, file.name, () => finish(file.path)));
                });

                listBox.replaceChildren(fragment);
            }

            async function loadDir(dirPath) {
                listBox.classList.add('is-loading');
                const res = await global.apiHelper.post(browseUrl, { path: dirPath });
                listBox.classList.remove('is-loading');

                if (!res) {
                    finish(null);
                    return;
                }
                currentData = res;
                pathInput.value = res.current_path || '';
                upBtn.disabled = !res.parent_path;
                filterInput.value = '';
                renderList();
            }

            upBtn.addEventListener('click', () => {
                if (currentData?.parent_path) loadDir(currentData.parent_path);
            });
            filterInput.addEventListener('input', renderList);
            clearBtn.addEventListener('click', () => {
                filterInput.value = '';
                renderList();
                filterInput.focus();
            });

            dialog.showModal();
            loadDir(startDir);
        });
    }

    // =======================================================================
    // Публичный API
    // =======================================================================
    // Примечание: createModal.completion регистрирует create-modal-completion.js
    global.createModal = {
        alert:       showAlert,
        confirm:     showConfirm,
        confirm_3btn: showConfirm3Btn,
        confirmUnsaved: confirmUnsavedChanges,
        form:        showForm,
        fileBrowser: showFileBrowser,
    };
})(window);