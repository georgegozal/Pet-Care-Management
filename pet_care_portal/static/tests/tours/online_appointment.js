import { registry } from "@web/core/registry";

// Starts on the login page, without a login.
registry.category("web_tour.tours").add("pet_care_online_appointment", {
    steps: () => [
        {
            content: "Fill in the email address",
            trigger: "input[name=login]",
            run: "edit anna",
        },
        {
            content: "Fill in the password",
            trigger: "input[name=password]",
            run: "edit Rex-and-Argo",
        },
        {
            content: "Log in",
            trigger: ".oe_login_buttons button[type=submit]",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "Start an appointment",
            trigger: ".o_portal_my_home a[href='/my/bookings/new']:contains(Make an Appointment)",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "The only pet is chosen already. Choose the type",
            trigger: "form:has(select[name=pet_id] option:selected:contains(Rex)) select[name=type_id]",
            run: "selectByLabel Check-up",
        },
        {
            content: "See when it is possible",
            trigger: "button:contains(Show Free Times)",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "Anyone is preselected. Choose the doctor",
            trigger: "#who:has(a.active:contains(Anyone who is free)) a:contains(doctor)",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "Look at a later week",
            trigger: ":has(#who a.active:contains(doctor)) a[rel=next]",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "Choose a time",
            trigger: ":has(a[rel=prev]) fieldset label:contains(10:00)",
            run: "click",
        },
        {
            content: "Write a note",
            trigger: "textarea[name=note]",
            run: "edit He limps",
        },
        {
            content: "Make the appointment",
            trigger: "button:contains(Make Appointment)",
            run: "click",
            expectUnloadPage: true,
        },
        {
            content: "It is confirmed",
            trigger: ".alert-success:contains(Your appointment is confirmed.)",
        },
    ],
});
