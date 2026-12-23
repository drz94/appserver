document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pr-urls').textContent);

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:           'Начало работы',
        editTitlePrefix:        'Редактирование: ',
        alertErrorTitle:        'Ошибка',
        alertReadError:         'Ошибка чтения базы данных',
        relationsTitleFallback: 'Связи',
        statusRemoved:          'Снят',
        statusInstalled:        'Установлен',
        duplicateTitle:         'Проверьте таблицу связей',
        duplicateMessage: (label, statusLabel) =>
            `Дублирование ${label} со статусом ${statusLabel}`,
        alertSaved:             'Сохранено успешно!',
        alertSavedTitle:        'Готово',
        deleteTitle:            'Удаление изделия',
        deleteBtn:              'Удалить',
        cancelBtn:              'Отмена',
        deleteMessage: (title) => `Удалить ${title}? Это действие нельзя отменить.`,
        fileNotFoundTitle:      'Файл не найден',
        createTitleDevice:      'Новый прибор',
        createTitleComponent:   'Новый компонент',
        createBtn:              'Создать',
        completionTitle:        'Подтвердить выполнение',
        completionBtn:          'Подтвердить',
        rowHint:                'Нажмите, чтобы отметить выполнение',
        tickOneTitle:           'Выполнено: Исполнитель',
        tickDoubleTitle:        'Выполнено: Исп. и БТК',
        progressText: (execDone, btkDone, total, btkTotal) =>
            btkTotal > 0
                ? `Исп.: ${execDone}/${total} · БТК: ${btkDone}/${btkTotal}`
                : `Исп.: ${execDone}/${total}`,
        passportOutdated:       'Версия паспорта не совпадает с актуальной, обновить?',
        passportUpdateTitle:    'Обновление паспорта',
        passportUpdateConfirm:  'Паспорт будет пересобран по актуальной версии шаблона. '
                              + 'Отметки о выполнении сохраняются у совпавших операций.',
        passportUpdateBtn:      'Обновить',
    };

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:       document.querySelector('.sidebar-panel'),
        welcome:         document.getElementById('welcomeMessage'),
        form:            document.getElementById('deviceForm'),
        title:           document.getElementById('device-config-form-title'),
        metaFields:      document.getElementById('pr-meta-fields'),
        tablesContainer: document.getElementById('pr-tables-container'),
        relationsTitle:  document.getElementById('pr-relations-title'),
        relationsWrap:   document.getElementById('pr-relations-table-wrap'),
        addDeviceBtn:    document.getElementById('addDeviceBtn'),
        addCompBtn:      document.getElementById('addCompBtn'),
    };

    const RELATION_SCHEMA_KEYS = new Set(['device_relations', 'component_relations']);

    // =======================================================================
    // 2. Состояние и локальный кеш (общий каркас — main/js/editor-common.js)
    // =======================================================================
    const store = window.editorCommon.createEditorStore();
    const { pageData, bucket, getEntry, cloneTables, absorbMeta, resetRelationsCache } = store;

    const openAttachment = window.editorCommon.createOpenAttachment({
        urls,
        strings: { fileNotFoundTitle: UI_STRINGS.fileNotFoundTitle },
    });
    const fileClickHandlers = {
        openAttachment: (row, ui) => openAttachment(row, ui),
    };

    const devicesTree   = JSON.parse(document.getElementById('devices-tree').textContent);
    const componentTree = JSON.parse(document.getElementById('component-tree').textContent);

    // Настройки дерева: ленивая подгрузка листьев + прогресс года.
    // doneStatuses — какие статусы считаем «выполненными» в счётчике «2026 (0/1)»:
    // completed = «Изготовлен», stored = «Сдан» (см. production/constants.py)
    const treeOpts = {
        leavesUrl:    urls.tree_leaves,
        doneStatuses: ['stored'],
    };

    window.createTree.render(
        {
            devices_tree:   devicesTree,
            component_tree: componentTree,
        },
        ['devices', 'components'],
        treeOpts
    );

    nodes.treePanel.querySelectorAll('details').forEach((d) => {
        if (!d.parentElement.closest('details')) {
            d.open = true;
        }
    });

    let currentType = null;
    let currentId   = null;
    let payload     = null;
    let baseTitle   = UI_STRINGS.initialTitle;
    let loadSeq     = 0;

    // =======================================================================
    // 3. Общие контролы UI (вкладки, поиск, кнопки действий и клик по дереву)
    // =======================================================================
    window.createTree.initAll({
        search: {
            searchUrl: urls.tree_search,
            leavesUrl: urls.tree_leaves,
        }
    });

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            // 1. Запоминаем текущую позицию скролла до перерисовки DOM
            const winScrollY = window.scrollY;
            const panelBody  = nodes.form.parentElement;
            const boxScrollY = panelBody ? panelBody.scrollTop : 0;

            nodes.form.classList.toggle('edit-mode', editMode);

            if (currentId) {
                nodes.title.firstChild.textContent = editMode
                    ? `${UI_STRINGS.editTitlePrefix}${baseTitle}`
                    : baseTitle;
            }

            if (payload) {
                renderMetaFields();
                renderDynamicTables();
                renderRelationsTable();
            }

            // 2. Возвращаем скролл на место после того, как браузер пересчитает высоту таблиц
            requestAnimationFrame(() => {
                window.scrollTo(0, winScrollY);
                if (panelBody) panelBody.scrollTop = boxScrollY;
            });
        },
        onSave:   handleSave,
        onDelete: handleDelete,
    });

    window.editorCommon.bindTreeSelection({
        actionsCtrl,
        onSave:       handleSave,
        ensureLoaded: ensureLoaded,
        selectItem:   selectItem,
    });

    function resetInterface() {
        currentType = null;
        currentId   = null;
        payload     = null;
        baseTitle   = UI_STRINGS.initialTitle;

        nodes.title.firstChild.textContent = baseTitle;
        nodes.form.style.display           = 'none';
        nodes.welcome.style.display        = 'flex';
        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));

        actionsCtrl.setSelection(false);
        // Адресная строка возвращается к /production/ (replaceState —
        // не плодим историю браузера на действия внутри страницы)
        if (window.location.pathname !== '/production/') {
            history.replaceState(null, '', '/production/');
        }
    }

    const highlightTreeNode = window.editorCommon.highlightTreeNode;

    // Раскрыть в дереве путь к изделию и выбрать его.
    // Листья ленивые: находим ветку года по template_id из карточки,
    // открываем всю цепочку и дожидаемся подгрузки листьев.
    async function revealInTree(type, id) {
        const panelId    = type === 'component' ? 'tab-components' : 'tab-devices';
        const panel      = document.getElementById(panelId);
        const templateId = getEntry(type, id)?.values?.template_id;

        if (!panel || !templateId || !window.createTree.loadLazy) {
            highlightTreeNode(type, id);
            return;
        }

        const candidates = [...panel.querySelectorAll('details.tree-lazy')].filter((d) => {
            try {
                const p = JSON.parse(d.dataset.lazyParams || '{}');
                return String(p.template_id) === String(templateId);
            } catch (e) { return false; }
        });

        // Веток года у шаблона может быть несколько — нужная та, где есть лист
        for (const lazy of candidates) {
            let parent = lazy.parentElement ? lazy.parentElement.closest('details') : null;
            while (parent) {
                parent.open = true;
                parent = parent.parentElement ? parent.parentElement.closest('details') : null;
            }
            lazy.open = true;
            await window.createTree.loadLazy(lazy, urls.tree_leaves);
            if (lazy.querySelector(`.tree-leaf[data-id="${String(id)}"]`)) break;
        }

        highlightTreeNode(type, id);
    }

    // =======================================================================
    // 4. Загрузка и выбор элемента
    // =======================================================================
    async function ensureLoaded(type, id) {
        if (getEntry(type, id) && pageData.relations_loaded[type]) return true;

        const seq   = ++loadSeq;
        const param = type === 'device' ? `device_id=${id}` : `component_id=${id}`;

        const data = await window.apiHelper.get(`${urls.get_instance}?${param}`);
        if (!data || seq !== loadSeq) return false;

        absorbMeta(data);

        bucket(type)[id] = {
            panel_title:      data.panel_title,
            values:           data.values    || {},
            tables:           data.tables    || {},
            relations:        data.relations || [],
        };

        return true;
    }

    function selectItem(type, id, options = {}) {
        const entry = getEntry(type, id);
        if (!entry) {
            window.createModal.alert(UI_STRINGS.alertReadError, UI_STRINGS.alertErrorTitle);
            return;
        }

        currentType = type;
        currentId   = id;

        // Адресная строка отражает выбранное изделие: /production/device/123/.
        // replaceState — не плодим историю браузера на каждый клик по дереву.
        const openUrlTpl = type === 'device' ? urls.open_device : urls.open_component;
        if (openUrlTpl) {
            history.replaceState({ type, id }, '', openUrlTpl.replace('/0/', `/${id}/`));
        }

        const relKey    = pageData.relations_schema_key[type]
            || (type === 'device' ? 'device_relations' : 'component_relations');

        payload = {
            table_schemas:        pageData.table_schemas,
            sources:              pageData.sources,
            fields:               pageData.schemas[type],
            relations_schema_key: relKey,
            available_relations:  pageData.available_relations[type] || [],
            panel_title:          entry.panel_title,
            values:               { ...(entry.values || {}) },
            tables:               cloneTables(entry.tables),
            relations:            (entry.relations || []).map(r => ({ ...r })),
        };

        baseTitle = entry.panel_title;

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.title.firstChild.textContent = baseTitle;

        actionsCtrl.setSelection(true);
        actionsCtrl.setEditMode(!!options.editMode);
    }

    // =======================================================================
    // 5. Сохранение и удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentId) return false;

        // Предварительная проверка таблицы связей:
        // одно и то же изделие (компонент или прибор) не может встречаться
        // дважды с одинаковым статусом.
        // Дублирует серверную проверку в production_service.save_instance.
        const seenPairs = new Set();
        for (const r of (payload.relations || [])) {
            if (!r.id || !r.kind) continue;
            const status = r.status || 'installed';
            const key = `${r.kind}|${r.id}|${status}`;
            if (seenPairs.has(key)) {
                const statusLabel = status === 'removed' ? UI_STRINGS.statusRemoved : UI_STRINGS.statusInstalled;
                await window.createModal.alert(
                    UI_STRINGS.duplicateMessage(r.label || r.id, statusLabel),
                    UI_STRINGS.duplicateTitle
                );
                return false;
            }
            seenPairs.add(key);
        }

        // readonly-таблицы (рабочий паспорт) не отправляем: сервер не
        // пересоздаёт их строки, отметки о выполнении остаются на месте
        const schemas        = payload.table_schemas || {};
        const writableTables = {};
        for (const [key, rows] of Object.entries(payload.tables || {})) {
            if ((schemas[key]?.ui || {}).readonly) continue;
            writableTables[key] = rows;
        }

        const result = await window.apiHelper.post(urls.save_instance, {
            object_type: currentType,
            object_id:   currentId,
            values:      payload.values,
            tables:      writableTables,
            relations:   payload.relations,
        });
        if (!result) return false;

        payload.relations = (payload.relations || []).filter(
            r => r && r.id && r.kind
        );

        if (result.tables) payload.tables = result.tables;
        if (result.values) Object.assign(payload.values, result.values);
        baseTitle = result.panel_title || baseTitle;

        bucket(currentType)[currentId] = {
            panel_title: baseTitle,
            values:      { ...payload.values },
            tables:      cloneTables(payload.tables),
            relations:   (payload.relations || []).map(r => ({ ...r })),
        };

        resetRelationsCache();

        if (currentType === 'device') {
            pageData.components = {};
        } else {
            pageData.devices = {};
        }

        // Дерево перерисуется с сохранением открытых веток (openState
        // в create-tree), ленивые ветки года догрузятся сами
        if (result.trees) {
            window.createTree.render(result.trees, ['devices', 'components'], treeOpts);
        }
        await revealInTree(currentType, currentId);
        actionsCtrl.setEditMode(false);
        await window.createModal.alert(UI_STRINGS.alertSaved, UI_STRINGS.alertSavedTitle);
        return true;
    }

    async function handleDelete() {
        if (!currentId) return;

        const confirmed = await window.createModal.confirm(
            UI_STRINGS.deleteMessage(baseTitle),
            UI_STRINGS.deleteTitle,
            UI_STRINGS.deleteBtn,
            UI_STRINGS.cancelBtn
        );
        if (!confirmed) return;

        const result = await window.apiHelper.post(urls.delete_instance, {
            object_type: currentType,
            object_id:   currentId,
        });
        if (!result) return;

        delete bucket(currentType)[currentId];
        resetRelationsCache();

        // Без принудительного раскрытия: открытые ветки восстанавливаются
        // через openState, ленивые папки года догружают листья сами
        if (result.trees) {
            window.createTree.render(result.trees, ['devices', 'components'], treeOpts);
        }
        resetInterface();
    }

    // =======================================================================
    // 6. Рендер полей и таблиц
    // =======================================================================
    function renderMetaFields() {
        window.createForm.render({
            container:    nodes.metaFields,
            fields:       payload.fields || [],
            values:       payload.values,
            sources:      payload.sources,
            isEditMode:   actionsCtrl.isEditMode,
        });
    }

    function renderDynamicTables() {
        window.editorCommon.renderDynamicTables({
            form:               nodes.form,
            tablesContainer:    nodes.tablesContainer,
            payload:            payload,
            relationSchemaKeys: RELATION_SCHEMA_KEYS,
            isEditMode:         actionsCtrl.isEditMode,
            urls:               urls,
            fileClickHandlers:  fileClickHandlers,
            // Функция (key, ui): completion ставится ТОЛЬКО таблицам
            // с ui.completion (рабочий паспорт). В остальных completion = null,
            // строки не кликабельны и угловых подсказок нет.
            extraRenderOptions: (key, ui) => ({
                onSelectChange: (row, idx, tr, changedColKey) => {
                    // Каскад «Должность → ФИО»
                    if (changedColKey === 'responsible_role') {
                        row.executor_id = null;
                        renderDynamicTables();
                    }
                },
                completion:      ui.completion ? handleCompleteRow : null,
                completionTitle: UI_STRINGS.rowHint,
                completionMarks: {
                    singleIcon:  '/static/main/img/tick-one.svg',
                    doubleIcon:  '/static/main/img/tick-double.svg',
                    singleTitle: UI_STRINGS.tickOneTitle,
                    doubleTitle: UI_STRINGS.tickDoubleTitle,
                },
            }),
            afterRenderSection: (key, ui, sectionEl) => {
                if (ui.completion && sectionEl) updatePassportNote(key, sectionEl);
            },
        });
    }

    // Приписка в заголовке секции: слот версии + слот счётчика.
    // Слот версии стилизуется по [data-note-slot="version"] (production.css) —
    // классы не навешиваем; пустой слот скрывает общее правило :empty.
    function updatePassportNote(key, sectionEl) {
        if (!sectionEl || !payload) return;

        const versionSlot  = window.createFoldableSection.noteSlot(sectionEl, 'version');
        const progressSlot = window.createFoldableSection.noteSlot(sectionEl, 'progress');
        if (!versionSlot || !progressSlot) return;

        const items    = payload.tables[key] || [];
        const total    = items.length;
        const execDone = items.filter(r => r.completion && r.completion.is_ok).length;
        // БТК считаем только по строкам, где он требуется
        const btkRows  = items.filter(r => r.btk_required !== false);
        const btkTotal = btkRows.length;
        const btkDone  = btkRows.filter(r => r.completion && r.completion.btk_is_ok).length;
        progressSlot.textContent = UI_STRINGS.progressText(execDone, btkDone, total, btkTotal);

        versionSlot.replaceChildren();
        if (key !== 'passport' || !payload.values.passport_outdated || actionsCtrl.isEditMode) return;

        const text = document.createElement('span');
        text.textContent = UI_STRINGS.passportOutdated;

        const btn = document.createElement('button');
        btn.type = 'button';
        btn.setAttribute('aria-label', UI_STRINGS.passportUpdateBtn);
        const img = document.createElement('img');
        img.src = '/static/main/img/update.svg';
        img.alt = '';
        btn.appendChild(img);
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            handleUpdatePassport();
        });

        versionSlot.append(text, btn);
    }
    // «Обновить»: пересборка паспорта по актуальной версии шаблона.
    // Сервер сохраняет отметки у совпавших операций (order + operation).
    let passportUpdating = false;
    async function handleUpdatePassport() {
        if (passportUpdating || !currentId) return;

        const ok = await window.createModal.confirm(
            UI_STRINGS.passportUpdateConfirm,
            UI_STRINGS.passportUpdateTitle,
            UI_STRINGS.passportUpdateBtn,
            UI_STRINGS.cancelBtn
        );
        if (!ok) return;

        passportUpdating = true;
        try {
            const result = await window.apiHelper.post(urls.update_passport, {
                object_type: currentType,
                object_id:   currentId,
            });
            if (!result) return;

            // Берём только паспортные таблицы: несохранённые правки других
            // таблиц и связей остаются в payload нетронутыми
            if (result.tables?.passport) payload.tables.passport = result.tables.passport;
            if (result.tables?.extra)    payload.tables.extra    = result.tables.extra;
            if (result.values) Object.assign(payload.values, result.values);

            // «Дата последней операции» — локальный пересчёт, как в handleCompleteRow
            const dates = (payload.tables.passport || [])
                .flatMap(r => [r.completion?.executor_date, r.completion?.btk_date])
                .filter(Boolean);
            payload.values.last_operation_date = dates.length ? dates.sort().at(-1) : null;

            // Локальный кеш — при возврате к изделию всё на месте
            const cached = bucket(currentType)[currentId];
            if (cached) {
                cached.tables = cloneTables(payload.tables);
                cached.values = { ...payload.values };
            }

            renderMetaFields();
            renderDynamicTables();   // флаг сброшен — предупреждение исчезнет само
        } finally {
            passportUpdating = false;
        }
    }

    // Плавающая галочка в паспорте → модалка отметки → POST complete-operation
    async function handleCompleteRow(row) {
        if (!row || !row.id) return;

        const src = payload.sources || {};
        // Списки ФИО по ролям: sources уже содержит role_<код> на каждую роль
        const employeesByRole = {};
        for (const [k, v] of Object.entries(src)) {
            if (k.startsWith('role_')) employeesByRole[k.slice(5)] = v;
        }

        // БТК требуется не для каждой операции. !== false — страховка:
        // если бэк ещё не отдаёт поле (undefined), поведение старое — БТК обязателен
        const btkRequired = row.btk_required !== false;

        const values = await window.createModal.completion({
            title:              UI_STRINGS.completionTitle,
            operationLabel:     `${row.order || ''} — ${row.operation || ''}`,
            norm:               row.norm || '',
            values:             { ...(row.completion || {}) },
            btkRequired:        btkRequired,
            roleOptions:        src.RESPONSIBLE_ROLE_CHOICES || [],
            employeeOptions:    src.employees_all || [],
            btkEmployeeOptions: src.btk_employees || [],
            employeesByRole:    employeesByRole,
            submitText:         UI_STRINGS.completionBtn,
            cancelText:         UI_STRINGS.cancelBtn,
        });
        if (!values) return;

        const result = await window.apiHelper.post(urls.complete_operation, {
            row_id:     row.id,
            completion: values,
        });
        if (!result) return;

        row.completion = result.completion;

        // Пересчитываем «Дата последней операции» локально, без запроса к серверу.
        // У строк без БТК btk_date просто null — flatMap/filter это переживает.
        const dates = (payload.tables.passport || [])
            .flatMap(r => [r.completion?.executor_date, r.completion?.btk_date])
            .filter(Boolean);
        payload.values.last_operation_date = dates.length ? dates.sort().at(-1) : null;

        // Локальный кеш тоже обновляем — при возврате к изделию отметки и дата на месте
        const cached = bucket(currentType)[currentId];
        if (cached) {
            cached.tables = cloneTables(payload.tables);
            cached.values = { ...payload.values };
        }

        renderMetaFields();
        // Перерисовываем таблицы: обновятся и угловые отметки, и счётчик
        renderDynamicTables();
    }

    async function openLinkedItem(row, fallbackType) {
        // kind приходит с бэка: 'component' | 'device'
        const targetType = row.kind || fallbackType;
        const targetId   = Number(row.id);
        if (!targetType || !targetId) return;

        const ok = await ensureLoaded(targetType, targetId);
        if (!ok) return;

        await revealInTree(targetType, targetId);
        selectItem(targetType, targetId);
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;
        const schema    = payload.table_schemas[schemaKey] || {};
        const ui        = schema.ui || {};
        if (nodes.relationsTitle) {
            nodes.relationsTitle.textContent = schema.title || UI_STRINGS.relationsTitleFallback;
        }
        if (!actionsCtrl.isEditMode) {
            payload.relations = (payload.relations || []).filter(r => r && r.id);
            payload.relations.sort((a, b) =>
                String(a.category_display || '').localeCompare(String(b.category_display || ''), 'ru')
                || String(a.subcategory_display || '').localeCompare(String(b.subcategory_display || ''), 'ru')
                || String(a.label || '').localeCompare(String(b.label || ''), 'ru')
            );
        }
        const section  = nodes.relationsWrap.closest('details');
        const hasItems = (payload.relations || []).length > 0;
        if (section) {
            if (ui.readonly && !hasItems) {
                section.style.display = 'none';
            } else {
                section.style.display = '';
                section.open = hasItems || actionsCtrl.isEditMode;
            }
        }

        window.createRelationsTable.render({
            ...ui,
            container:        nodes.relationsWrap,
            columns:          schema.columns || [],
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            defaultNewRow:    { kind: '', id: '', category: '', subcategory: '', status: 'installed' },
            availableOptions: payload.available_relations || [],
            onItemLinkClick:  (row) => openLinkedItem(
                row, currentType === 'device' ? 'component' : 'device'
            ),
        });
    }

    // =======================================================================
    // 7. Создание нового объекта
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));

    // «100-102, 253» → ['100', '101', '102', '253']; null — если строка
    // некорректна. Допустимы только цифры, запятые, дефисы и пробелы.
    // Зеркало production_service.expand_serial_numbers (сервер перепроверяет).
    function expandSerialNumbers(value) {
        const raw = String(value ?? '').trim();
        if (!raw || !/^[\d\s,-]+$/.test(raw)) return null;

        const result = [];
        for (const part of raw.split(',')) {
            const p = part.trim();
            if (!p) continue;
            if (p.includes('-')) {
                const bounds = p.split('-').map((b) => b.trim());
                if (bounds.length !== 2 || !bounds.every((b) => /^\d+$/.test(b))) return null;
                const start = parseInt(bounds[0], 10);
                const end   = parseInt(bounds[1], 10);
                if (end < start || end - start + 1 > 500) return null;
                for (let n = start; n <= end; n++) result.push(String(n));
            } else if (/^\d+$/.test(p)) {
                result.push(p);
            } else {
                return null;
            }
        }
        if (!result.length || result.length > 500) return null;
        return [...new Set(result)];   // повторы в строке — одно изделие
    }

    // Сегодняшняя дата в формате YYYY-MM-DD (локальная дата браузера).
    function todayISODate() {
        const d  = new Date();
        const mm = String(d.getMonth() + 1).padStart(2, '0');
        const dd = String(d.getDate()).padStart(2, '0');
        return `${d.getFullYear()}-${mm}-${dd}`;
    }

    async function openCreateModal(type) {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirmUnsaved(handleSave);
            if (!ok) return;
            if (currentId) selectItem(currentType, currentId, { editMode: false });
        }

        const data = await window.apiHelper.get(`${urls.get_schema}?type=${type}`);
        if (!data) return;

        pageData.sources = data.sources || pageData.sources;

        const createFields = (data.fields || []).filter(
            (f) => !f.readonly && f.key !== 'status'
        );
        const tplField = createFields.find((f) => f.key === 'template_id');
        const noun = type === 'device' ? 'приборы' : 'компоненты';

        // POST создания с доступом к телу ошибки (список занятых зав. №).
        // Общий alert apiHelper'а здесь отключён (throwOnError) — разбор наш.
        async function createRequest(values) {
            try {
                const result = await window.apiHelper.request(urls.create_instance, {
                    method: 'POST',
                    body:   JSON.stringify({ object_type: type, values }),
                    throwOnError: true,
                });
                return { result };
            } catch (err) {
                const existing = err.data?.existing_serials;
                if (Array.isArray(existing) && existing.length) return { conflict: existing };
                return { error: err.message };
            }
        }

        // Цикл: при любой ошибке ввода модалка возвращается с введёнными
        // значениями (initialValues), а не сбрасывается на страницу
        let initialValues = { created_at: todayISODate() };
        let result = null;

        while (!result) {
            const values = await window.createModal.form({
                title:         type === 'device' ? UI_STRINGS.createTitleDevice : UI_STRINGS.createTitleComponent,
                fields:        createFields,
                sources:       pageData.sources,
                initialValues: initialValues,
                submitText:    UI_STRINGS.createBtn,
            });
            if (!values) return;   // «Отмена» — единственный выход на страницу

            // Групповое создание: «100-200, 253» в поле Зав. №
            const serials = expandSerialNumbers(values.serial_number);
            if (!serials) {
                await window.createModal.alert('Проверьте заводские номера', 'Внимание');
                initialValues = values;
                continue;
            }

            const tplOpt = (tplField?.options || []).find(
                (o) => String(o.value) === String(values.template_id)
            );
            const shortName = tplOpt?.label || 'выбранного шаблона';

            if (serials.length > 1) {
                const ok = await window.createModal.confirm(
                    `Будут созданы ${noun} ${shortName}:\n${serials.join(', ')}`,
                    'Создание изделий', 'Создать', 'Отмена'
                );
                if (!ok) {
                    initialValues = values;
                    continue;
                }
            }

            let attempt = await createRequest(values);

            // Часть номеров уже занята — предлагаем создать остальные
            if (attempt.conflict) {
                const existing = attempt.conflict;
                const rest = serials.filter((s) => !existing.includes(s));
                if (!rest.length) {
                    await window.createModal.alert(
                        `Заводские номера уже существуют: ${existing.join(', ')}`,
                        'Внимание'
                    );
                    initialValues = values;
                    continue;
                }
                const ok = await window.createModal.confirm(
                    `Заводские номера ${existing.join(', ')} уже существуют — `
                    + `будут созданы остальные:\n${rest.join(', ')}`,
                    'Создание изделий', 'Создать', 'Отмена'
                );
                if (!ok) {
                    initialValues = values;
                    continue;
                }
                values.serial_number = rest.join(', ');
                attempt = await createRequest(values);
            }

            if (attempt.error) {
                await window.createModal.alert(attempt.error, 'Ошибка');
                initialValues = values;
                continue;
            }
            if (!attempt.result) {
                initialValues = values;
                continue;
            }
            result = attempt.result;
        }

        resetRelationsCache();

        if (result.trees) {
            window.createTree.render(result.trees, ['devices', 'components'], treeOpts);
        }

        const createdCount = Array.isArray(result.object_ids) ? result.object_ids.length : 1;
        if (createdCount > 1) {
            await window.createModal.alert(`Создано изделий: ${createdCount}`, 'Готово');
        }

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;

        // Раскрываем дерево к первому созданному и выбираем его (просмотр)
        await revealInTree(type, result.object_id);
        selectItem(type, result.object_id);
    }

    // Прямая ссылка на изделие (/production/device/123/):
    // initial отдаёт view через json_script. Вызывать последним —
    // см. комментарий в editor-common.js.
    window.editorCommon.initDirectLink({
        elementId: 'pr-initial',
        welcomeEl: nodes.welcome,
        open: async (type, id) => {
            if (!await ensureLoaded(type, id)) return false;
            await revealInTree(type, id);
            selectItem(type, id);
            return true;
        },
    });
});