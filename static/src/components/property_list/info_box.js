/** @odoo-module **/
import { Component } from "@odoo/owl";

export class InfoBox extends Component {
    static template = "real_estate.InfoBox";
    static props = {
        title: String,
        slots: { type: Object, optional: true },
    };
}