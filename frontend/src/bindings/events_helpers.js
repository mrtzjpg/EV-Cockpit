export const DomEventsHelpersMixin = (Base) => class extends Base {
  _bindClose(root, dlgId, btnId, onClose) {
    const dlg = root.getElementById(dlgId);
    const closeNow = () => {
      if (dlg.open) dlg.close();
    };
    root.getElementById(btnId).addEventListener("click", closeNow);
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) closeNow();
    });
    dlg.addEventListener("close", () => {
      if (onClose) onClose();
      const sIdx = this._sheetStack.indexOf(dlg);
      if (sIdx !== -1) this._sheetStack.splice(sIdx, 1);
      if (dlg._closedByPopstate) {
        dlg._closedByPopstate = false;
        return;
      }
      if (dlg._skipHistoryBack) {
        dlg._skipHistoryBack = false;
        return;
      }
      try {
        if (
          window.history.state &&
          window.history.state._evHeroInst === this._instId &&
          window.history.state._evHeroSheet === dlg.id
        ) {
          this._ignoreNextPopstate += 1;
          window.history.back();
        }
      } catch {}
    });
  }

  _bindPopupTrigger(root, btnId, popupId, onOpen = null) {
    const b = root.getElementById(btnId);
    if (!b) return;
    b.addEventListener("click", () => {
      const dlg = root.getElementById(popupId);
      if (!dlg) return;
      if (typeof onOpen === "function") onOpen();
      this._showSheetModal(dlg);
      if (typeof onOpen === "function") {
        requestAnimationFrame(() => onOpen());
      }
    });
  }
};
