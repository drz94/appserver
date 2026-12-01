window.cascadeHelper = {
    normalizeKeys(controllingKeys) {
        return Array.isArray(controllingKeys)
            ? controllingKeys
            : (controllingKeys ? [controllingKeys] : []);
    },

    isParentReady(controllingKeys, dataObj) {
        const keys = this.normalizeKeys(controllingKeys);
        return keys.every(k => String(dataObj?.[k] ?? '').trim() !== '');
    },

    filterOptions(controllingKeys, controlledField, dataObj, sources = {}) {
        const baseOptions = controlledField.options || [];
        const keys = this.normalizeKeys(controllingKeys);

        if (!keys.length) return baseOptions;
        if (!this.isParentReady(keys, dataObj)) return [];

        // 1. Фильтрация через карту соответствий:
        // controlledField.source_map = 'category_to_subcategories'
        if (controlledField.source_map) {
            const parentVal = dataObj[keys[0]];
            const allowed = (sources[controlledField.source_map] || {})[parentVal];
            if (!Array.isArray(allowed)) return [];

            const allowedSet = new Set(allowed.map(a => {
                const v = Array.isArray(a) ? a[0] : (a && typeof a === 'object' ? a.value : a);
                return String(v ?? '');
            }));

            return baseOptions.filter(o => allowedSet.has(String(o?.value ?? o)));
        }

        // 2. Прямая фильтрация по атрибутам опций.
        // filterByKeys может отличаться от ключей родителя.
        const filterKeys = Array.isArray(controlledField.filterByKeys)
            ? controlledField.filterByKeys
            : (controlledField.filterByKey ? [controlledField.filterByKey] : keys);

        return baseOptions.filter(opt => filterKeys.every((fk, i) => {
            const dataKey = keys[Math.min(i, keys.length - 1)];
            return String(opt?.[fk] ?? '') === String(dataObj?.[dataKey] ?? '');
        }));
    }
};