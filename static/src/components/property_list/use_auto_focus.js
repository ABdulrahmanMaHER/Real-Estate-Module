/** @odoo-module **/
import { useRef, useEffect } from "@odoo/owl";

    export function useAutoFocus(refName) {
        const ref = useRef(refName);
        useEffect(
            (el) => {
                if (el) {
                    el.focus();
                }
            },
            () => [ref.el]
        );
        return ref;
    }
   export function useDocumentTitle(getTitle) {
       useEffect(
           (title) => {
               const old = document.title;
               document.title = title;
               return () => { document.title = old; };
           },
           () => [getTitle()]
       );
   }