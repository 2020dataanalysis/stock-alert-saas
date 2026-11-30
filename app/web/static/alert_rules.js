"use strict";

const alertTypeButtons = document.querySelectorAll(
    "[data-alert-type]"
);

const alertTypePanels = document.querySelectorAll(
    ".alert-type-panel"
);

function selectAlertType(selectedType) {
    alertTypeButtons.forEach((button) => {
        const selected =
            button.dataset.alertType === selectedType;

        button.setAttribute(
            "aria-expanded",
            String(selected)
        );
    });

    alertTypePanels.forEach((panel) => {
        panel.hidden =
            panel.id !== `alert-panel-${selectedType}`;
    });
}

alertTypeButtons.forEach((button) => {
    button.addEventListener("click", () => {
        selectAlertType(button.dataset.alertType);
    });
});


const gapperScope = document.getElementById(
    "gapper-scope"
);

const gapperSymbol = document.getElementById(
    "gapper-symbol"
);

const gapperTicker = document.getElementById(
    "gapper-ticker"
);

const gapperSpecificSymbol = document.getElementById(
    "gapper-specific-symbol"
);


function updateGapperScope() {
    const specific = gapperScope.value === "specific";

    gapperSpecificSymbol.hidden = !specific;
    gapperTicker.disabled = !specific;
    gapperTicker.required = specific;

    gapperSymbol.value = specific
        ? gapperTicker.value.trim().toUpperCase()
        : "*";
}


if (gapperScope) {
    gapperScope.addEventListener(
        "change",
        updateGapperScope
    );

    gapperTicker.addEventListener(
        "input",
        updateGapperScope
    );

    updateGapperScope();
}
