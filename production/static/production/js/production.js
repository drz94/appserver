document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pr-urls').textContent);

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    //    База (общая с паспортами) — в editor-common.js.
    // =======================================================================
    const UI_STRINGS = {
        ...window.editorCommon.BASE_UI_STRINGS,
        editTitlePrefix:        'Редактирование: ',
        deleteTitle:            'Удаление изделия',
        deleteMessage: (title) => `Удалить ${title}? Это действие нельзя отменить.`,
        statusRemoved:          'Снят',
        statusInstalled:        'Установлен',
        duplicateTitle:         'Проверьте таблицу связей',
        duplicateMessage: (label, statusLabel) =>
            `Дублирование ${label} со статусом ${statusLabel}`,
        createTitleDevice:      'Новый прибор',
        createTitleComponent:   'Новый компонент',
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
        passportVersions:       (from, to) => `v${from} → v${to}`,
        passportUpdateTitle:    'Обновление паспорта',
        passportUpdateConfirm:  'Паспорт будет пересобран по актуальной версии шаблона. '
                              + 'Отметки о выполнении сохраняются у совпавших операций.',
        passportUpdateBtn:      'Обновить',
        passportUpdateBusy:     'Обновление…',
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

    const RELATION_SCHEMA_KEYS = window.editorCommon.RELATION_SCHEMA_KEYS;

    // =======================================================================
    // 2. Состояние и локальный кеш (общий каркас — main/js/editor-common.js)
    // =======================================================================
    const store = window.editorCommon.createEditorStore();
    const { pageData, bucket, getEntry, cloneTables, resetRelationsCache } = store;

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
    // Только после первого render: дальше openState восстанавливается сам
    window.editorCommon.expandRootBranches(nodes.treePanel);

    let currentType = null;
    let currentId   = null;
    let payload     = null;
    let baseTitle   = UI_STRINGS.initialTitle;

    // БТК требуется не каждой операции. Единственная точка правды для счётчика
    // в заголовке и для модалки — иначе они разъезжаются. undefined/null —
    // страховка для старых ответов (БТК обязателен), явный false/0 — не нужен.
    function isBtkRequired(row) {
        const v = row ? row.btk_required : undefined;
        if (v === undefined || v === null) return true;
        return !(v === false || v === 0 || v === 'false' || v === '0');
    }

    // Паспортные таблицы: рабочий паспорт (ui.completion) и доп. поля.
    function passportTableKeys() {
        if (!payload) return [];
        const schemas = payload.table_schemas || {};
        const keys = Object.keys(payload.tables || {}).filter((k) => {
            const s = schemas[k] || {};
            return s.owner === 'passport'
                || (s.ui || {}).completion
                || k === 'passport'
                || k === 'extra';
        });
        return keys.length
            ? keys
            : ['passport', 'extra'].filter((k) => payload.tables[k]);
    }

    // «Дата последней операции» — локальный пересчёт по отметкам паспорта.
    // У строк без БТК btk_date просто null — flatMap/filter это переживает.
    function recalcLastOperationDate() {
        if (!payload) return;
        const schemas = payload.table_schemas || {};
        const rows = Object.entries(payload.tables || {})
            .filter(([k]) => ((schemas[k] || {}).ui || {}).completion || k === 'passport')
            .flatMap(([, items]) => items || []);
        const dates = rows
            .flatMap(r => [r.completion?.executor_date, r.completion?.btk_date])
            .filter(Boolean);
        payload.values.last_operation_date = dates.length ? dates.sort().at(-1) : null;
    }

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
            window.editorCommon.keepScroll(nodes.form.parentElement, () => {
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
        // Адресная строка возвращается к /production/ (replaceState —
        // не плодим историю браузера на действия внутри страницы)
        window.editorCommon.showWelcome({ nodes, actionsCtrl, homeUrl: '/production/' });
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
    const ensureLoaded = window.editorCommon.createLoader({
        store,
        url:       urls.get_instance,
        paramName: (t) => (t === 'device' ? 'device_id' : 'component_id'),
        normalize: (data) => {
            const values = { ...(data.values || {}) };
            // Страховка: флаг устаревания может приехать и корнем ответа
            if (values.passport_outdated === undefined && data.passport_outdated !== undefined) {
                values.passport_outdated = data.passport_outdated;
            }
            return values;
        },
    });

    function selectItem(type, id, options = {}) {
        return window.editorCommon.selectCard({
            nodes, actionsCtrl, store, urls, type, id,
            editMode:    options.editMode,
            formatTitle: (entry) => entry.panel_title,
            onSelected:  (sel) => {
                currentType = sel.type; currentId = sel.id;
                payload = sel.payload;  baseTitle = sel.title;
            },
        });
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

        // Списки связей + кеш противоположного типа (составы могли измениться)
        window.editorCommon.invalidateCaches(store, currentType);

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
        // Кеш противоположного типа тоже сбрасываем: удалённый компонент
        // не должен остаться в чужих составах/карточках
        window.editorCommon.invalidateCaches(store, currentType);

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

    // Предупреждение об устаревшем паспорте показываем один раз за перерисовку —
    // у изделия одна паспортная секция с отметками, дубль кнопки не нужен.
    let passportNoteShown = false;

    function renderDynamicTables() {
        passportNoteShown = false;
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
                if (ui.completion && sectionEl) updatePassportNote(key, ui, sectionEl);
            },
        });
    }

    // Приписка в заголовке секции: слот версии + слот счётчика.
    // Слот версии стилизуется по [data-note-slot="version"] (production.css) —
    // классы не навешиваем; пустой слот скрывает общее правило :empty.
    function updatePassportNote(key, ui, sectionEl) {
        if (!sectionEl || !payload) return;
        const versionSlot  = window.createFoldableSection.noteSlot(sectionEl, 'version');
        const progressSlot = window.createFoldableSection.noteSlot(sectionEl, 'progress');
        if (!versionSlot || !progressSlot) return;

        const items    = payload.tables[key] || [];
        const total    = items.length;
        const execDone = items.filter(r => r.completion && r.completion.is_ok).length;
        // БТК считаем только по строкам, где он требуется — тем же правилом,
        // по которому модалка решает рисовать блок БТК
        const btkRows  = items.filter(isBtkRequired);
        const btkTotal = btkRows.length;
        const btkDone  = btkRows.filter(r => r.completion && r.completion.btk_is_ok).length;
        progressSlot.textContent = UI_STRINGS.progressText(execDone, btkDone, total, btkTotal);

        versionSlot.replaceChildren();
        if (passportNoteShown || !payload.values.passport_outdated || actionsCtrl.isEditMode) return;

        const text = document.createElement('span');
        text.textContent = UI_STRINGS.passportOutdated;
        versionSlot.appendChild(text);

        const from = payload.values.passport_version;
        const to   = payload.values.passport_template_version;
        if (from !== undefined && from !== null && to !== undefined && to !== null
            && String(from) !== String(to)) {
            const ver = document.createElement('span');
            ver.textContent = UI_STRINGS.passportVersions(from, to);
            versionSlot.appendChild(ver);
        }

        const btn = document.createElement('button');
        btn.type = 'button';
        btn.disabled = passportUpdating;
        btn.setAttribute('aria-label', passportUpdating
            ? UI_STRINGS.passportUpdateBusy
            : UI_STRINGS.passportUpdateBtn);
        btn.setAttribute('aria-busy', passportUpdating ? 'true' : 'false');
        const img = document.createElement('img');
        img.src = '/static/main/img/update.svg';
        img.alt = '';
        btn.appendChild(img);
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            handleUpdatePassport();
        });
        versionSlot.appendChild(btn);
        passportNoteShown = true;
    }

    // «Обновить»: пересборка паспорта по актуальной версии шаблона.
    // Сервер сохраняет отметки у совпавших операций (order + operation).
    let passportUpdating = false;

    async function handleUpdatePassport() {
        if (passportUpdating || !currentType || !currentId || !payload) return;
        const ok = await window.createModal.confirm(
            UI_STRINGS.passportUpdateConfirm,
            UI_STRINGS.passportUpdateTitle,
            UI_STRINGS.passportUpdateBtn,
            UI_STRINGS.cancelBtn
        );
        if (!ok) return;

        passportUpdating = true;
        renderDynamicTables();   // кнопка гаснет — видно, что запрос пошёл
        try {
            const result = await window.apiHelper.post(urls.update_passport, {
                object_type: currentType,
                object_id:   currentId,
            });
            if (!result) return;

            // Берём только паспортные таблицы: несохранённые правки других
            // таблиц и связей остаются в payload нетронутыми
            for (const k of passportTableKeys()) {
                if (result.tables?.[k]) payload.tables[k] = result.tables[k];
            }
            if (result.values) Object.assign(payload.values, result.values);
            // Пересборка прошла — предупреждение обязано исчезнуть даже если
            // сервер не вернул флаг явно
            payload.values.passport_outdated = result.values?.passport_outdated ?? false;
            recalcLastOperationDate();

            // Локальный кеш — при возврате к изделию всё на месте
            const cached = bucket(currentType)[currentId];
            if (cached) {
                cached.tables = cloneTables(payload.tables);
                cached.values = { ...payload.values };
            }
            renderMetaFields();
        } finally {
            passportUpdating = false;
            renderDynamicTables();   // флаг сброшен — предупреждение исчезнет само
        }
    }

    // Плавающая галочка в паспорте → модалка отметки → POST complete-operation
    async function handleCompleteRow(row) {
        if (!row || !row.id) return;
        // Справочники + списки ФИО по ролям (role_<код> → employees_by_role) —
        // тот же расчёт, что и для таблиц в renderDynamicTables
        const src = window.editorCommon.buildTableSources(payload.sources);
        const employeesByRole = src.employees_by_role;
        const btkRequired = isBtkRequired(row);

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

        // Без БТК отметки не отправляем вовсе — иначе в базе останутся
        // старые btk_* и строка получит двойную галочку
        if (!btkRequired) {
            values.btk_id     = null;
            values.btk_date   = null;
            values.btk_actual = '';
            values.btk_is_ok  = false;
        }

        const result = await window.apiHelper.post(urls.complete_operation, {
            row_id:     row.id,
            completion: values,
        });
        if (!result) return;

        row.completion = result.completion;
        recalcLastOperationDate();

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

    const openLinkedItem = window.editorCommon.createLinkedItemOpener({
        ensureLoaded,
        revealNode: revealInTree,
        selectItem: (t, id) => selectItem(t, id),
        getFallbackType: () => (currentType === 'device' ? 'component' : 'device'),
    });

    function renderRelationsTable() {
        payload.relations = window.editorCommon.renderRelations({
            wrap:             nodes.relationsWrap,
            titleEl:          nodes.relationsTitle,
            schema:           payload.table_schemas[payload.relations_schema_key] || {},
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            availableOptions: payload.available_relations || [],
            defaultNewRow:    { kind: '', id: '', category: '', subcategory: '', status: 'installed' },
            onItemLinkClick:  openLinkedItem,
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
        const canProceed = await window.editorCommon.guardUnsaved({
            actionsCtrl, onSave: handleSave, currentType, currentId, selectItem,
        });
        if (!canProceed) return;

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
                await window.createModal.alert('Проверьте заводские номера', UI_STRINGS.warningTitle);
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
                    'Создание изделий', UI_STRINGS.createBtn, UI_STRINGS.cancelBtn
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
                        UI_STRINGS.warningTitle
                    );
                    initialValues = values;
                    continue;
                }
                const ok = await window.createModal.confirm(
                    `Заводские номера ${existing.join(', ')} уже существуют — `
                    + `будут созданы остальные:\n${rest.join(', ')}`,
                    'Создание изделий', UI_STRINGS.createBtn, UI_STRINGS.cancelBtn
                );
                if (!ok) {
                    initialValues = values;
                    continue;
                }
                values.serial_number = rest.join(', ');
                attempt = await createRequest(values);
            }

            if (attempt.error) {
                await window.createModal.alert(attempt.error, UI_STRINGS.alertErrorTitle);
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
            await window.createModal.alert(`Создано изделий: ${createdCount}`, UI_STRINGS.alertSavedTitle);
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