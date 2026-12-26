(function () {
  "use strict";

  window.DDStartupFactory = function (context) {
    const {
      $, setText, setState, showApp, showDrifterSelection, setSelectionVisible, showError, render, runtime,
    } = context;

    function closeSaveDialogs() {
      for (const id of ["saved-game-dialog", "save-replacement-dialog", "save-unavailable-dialog"]) {
        if ($(id).open) $(id).close();
      }
    }

    function showStartupDialog(id) {
      setState(null);
      showApp();
      setSelectionVisible(false);
      $("overworld-screen").hidden = true;
      $("battle-screen").hidden = true;
      closeSaveDialogs();
      $(id).showModal();
    }

    function showSaveUnavailable(message) {
      setText(
        "save-unavailable-message",
        message || "The existing save could not be read. It has not been changed.",
      );
      showStartupDialog("save-unavailable-dialog");
    }

    async function openStartupFlow() {
      try {
        const status = await runtime.startupStatus();
        if (status.status === "missing") showDrifterSelection();
        else if (status.status === "valid") showStartupDialog("saved-game-dialog");
        else showSaveUnavailable(status.error);
      } catch (error) {
        showError(error);
        console.error(error);
      }
    }

    async function openNewGameFlow() {
      try {
        const result = await runtime.requestNewGame();
        if (result.status === "selection") showDrifterSelection();
        else if (result.status === "confirmation") showStartupDialog("save-replacement-dialog");
        else showSaveUnavailable(result.error);
      } catch (error) {
        showError(error);
        console.error(error);
      }
    }

    async function continueSavedGame() {
      try {
        const result = await runtime.continueGame();
        if (result.status !== "loaded") {
          if (result.status === "missing") showDrifterSelection();
          else showSaveUnavailable(result.error);
          return;
        }
        closeSaveDialogs();
        setState(result.view);
        render();
      } catch (error) {
        showSaveUnavailable(`${error.name || "Error"}: ${error.message || error}`);
        console.error(error);
      }
    }

    async function confirmNewGame() {
      try {
        const result = await runtime.confirmNewGame(true);
        if (result.status === "selection" || result.status === "missing") showDrifterSelection();
        else showSaveUnavailable(result.error);
      } catch (error) {
        showSaveUnavailable(`${error.name || "Error"}: ${error.message || error}`);
        console.error(error);
      }
    }

    async function cancelNewGameConfirmation() {
      try {
        const status = await runtime.confirmNewGame(false);
        if (status.status === "valid") showStartupDialog("saved-game-dialog");
        else if (status.status === "missing") showDrifterSelection();
        else showSaveUnavailable(status.error);
      } catch (error) {
        showSaveUnavailable(`${error.name || "Error"}: ${error.message || error}`);
        console.error(error);
      }
    }

    async function retrySaveDetection() {
      try {
        const status = await runtime.startupStatus();
        if (status.status === "valid") showStartupDialog("saved-game-dialog");
        else if (status.status === "missing") showDrifterSelection();
        else showSaveUnavailable(status.error);
      } catch (error) {
        showSaveUnavailable(`${error.name || "Error"}: ${error.message || error}`);
        console.error(error);
      }
    }

    function returnToTitle() {
      closeSaveDialogs();
      $("app").hidden = true;
      $("start-screen").hidden = false;
      $("start").disabled = false;
      setText("start", "Start");
    }

    return {
      closeSaveDialogs,
      showStartupDialog,
      showSaveUnavailable,
      openStartupFlow,
      openNewGameFlow,
      continueSavedGame,
      confirmNewGame,
      cancelNewGameConfirmation,
      retrySaveDetection,
      returnToTitle,
    };
  };
})();
