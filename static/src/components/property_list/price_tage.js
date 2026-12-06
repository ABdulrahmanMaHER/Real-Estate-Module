/** @odoo-module **/
import { Component } from "@odoo/owl";

export class PriceTag extends Component {
    static template = "real_estate.PriceTag";
    static props = {
        amount: Number,
        currency: String,
        onPriceClick: { type: Function, optional: true },
    };

    onClick() {
        if (this.props.onPriceClick) {
            this.props.onPriceClick(this.props.amount);
        }
    }

}