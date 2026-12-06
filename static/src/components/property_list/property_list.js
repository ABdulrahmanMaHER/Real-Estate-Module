/** @odoo-module **/
import {
    Component, useState,
    onWillStart, onWillRender, onRendered, onMounted,
    onWillUpdateProps, onWillPatch, onPatched, onWillUnmount,
} from "@odoo/owl";
import { kanbanView } from "@web/views/kanban/kanban_view";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { PriceTag } from "./price_tage";
import { InfoBox } from "./info_box";
import { useAutoFocus, useDocumentTitle } from "./use_auto_focus";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";

export class PropertyList extends Component {
    static template = "real_estate.PropertyList";
    static components = { PriceTag, InfoBox };

setup() {
    this.orm = useService("orm");
    this.action = useService("action");
    this.states = ["all", "draft", "pending", "sold", "closed"];
    this.state = useState({ filter: "all", search: "" });
    this.dialog = useService("dialog");
    this.notification = useService("notification");

    console.log("1. setup");
    onWillStart(() => console.log("2. onWillStart"));
    onWillRender(() => console.log("3. onWillRender"));
    onRendered(() => console.log("4. onRendered"));
    this.timer = setInterval(() => console.log("Tic Tac"), 2000)
    onMounted(() => this.timer);

    onWillUpdateProps(() => console.log("A. onWillUpdateProps"));
    onWillPatch(() => console.log("B. onWillPatch"));
    onPatched(() => console.log("C. onPatched"));
    onWillUnmount(() => clearInterval(this.timer));
    this.searchInput = useAutoFocus("searchInput");
    useDocumentTitle(() => `${this.state.filter}`);
}

    // Records already filtered by the search bar
    get records() {
        return this.props.list.records;
    }

    // Your chip filter, applied on top of the search bar result
    get filteredRecords() {
        if (this.state.filter === "all") {
            return this.records;
        }
        return this.records.filter((r) => r.data.state === this.state.filter);
    }

    setFilter(value) {
        this.state.filter = value;
    }

    imageUrl(record) {
        const unique = record.data.write_date ? record.data.write_date.ts : "";
        return `/web/image/property/${record.resId}/image?unique=${unique}`;
    }

    deleteProperty(record) {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Delete property"),
            body: _t("Are you sure you want to delete %s?", record.data.name),
            confirmLabel: _t("Delete"),
            confirm: async () => {
                await this.orm.unlink("property", [record.resId]);
                await this.props.list.model.load();
                this.notification.add(_t("Property deleted"), { type: "success" });
            },
            cancel: () => {},
        });
    }

    openOwner(record) {
       const partner = record.data.partner_id;
       this.action.doAction({
           type: "ir.actions.act_window",
           res_model: "res.partner",
           res_id: partner[0],
           views: [[false, "form"]],
           target: "current",
       });
   }

    showPrice(amount) {
        this.notification.add(`Expected price: ${amount.toLocaleString()} EGP`, {
            type: "warning",
            title: "Price",
        });
    }

}

export const propertyCustomCardsView = {
    ...kanbanView,
    Renderer: PropertyList,
};

registry.category("views").add("property_custom_cards", propertyCustomCardsView);