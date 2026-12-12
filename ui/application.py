"""Concise application routes tied to the exact edition that supports them."""

import json
from ui.application_evidence import EVIDENCE
import streamlit as st

# Hash keys prevent instructions from carrying over to unrelated uploads or editions.
GUIDES = {
    "6f45193573e170b603e05d76ac671f8c0a2d299b4a46e8dc841cfab7761ac4eb": (
        "National Scholarship Portal",
        [
            (
                "Prepare for One-Time Registration (OTR). Have an active mobile number, Aadhaar number or enrolment ID, and the mobile linked to Aadhaar ready.",
                3,
            ),
            (
                "Sign in with your Aadhaar or OTR number. Select your domicile state and Post-Matric to generate an application ID.",
                4,
            ),
            (
                "Under My Application, complete your personal and academic details. Select the PM-USP Central Sector scholarship, upload the requested documents and submit.",
                4,
            ),
            (
                "Ask your institution to verify the submitted application before the verification cutoff.",
                8,
            ),
        ],
    ),
    "0c9e2041dd1b66b4ae0104fdb963c477acae517f183775f0880749ce4812c31b": (
        "National Scholarship Portal",
        [
            (
                "Submit your fresh or renewal application through the National Scholarship Portal.",
                2,
            ),
            (
                "Follow up with your institution for verification. The application also goes through state-level verification.",
                3,
            ),
        ],
    ),
    "5a1d66c706320b784d64b7dc33db3e1938a8bc82338df0967785574c14e2a594": (
        "State or Union Territory identification process",
        [
            (
                "Check that your land-ownership record is up to date. The state or Union Territory uses it to identify eligible families.",
                6,
            ),
            (
                "Provide the self-declaration requested by the state or Union Territory for eligibility verification.",
                6,
            ),
            (
                "Check the village beneficiary list. If your eligible family is missing, request a review.",
                6,
            ),
        ],
    ),
    "bea3f55ade5f124ec2eb3be6ec710539aa76b8355d61e8d5e3a773273cd46ebe": (
        "Common Service Centre or PM Vishwakarma portal",
        [
            ("Gather your Aadhaar, mobile number, bank details and ration card.", 29),
            (
                "If you have no ration card, prepare the Aadhaar numbers of your family members as defined in the guidelines.",
                30,
            ),
            (
                "Apply through a Common Service Centre or the PM Vishwakarma portal and complete Aadhaar-based biometric authentication. Enrolment is free.",
                30,
            ),
            (
                "Your registration goes through a three-tier verification and approval process.",
                31,
            ),
        ],
    ),
    "74c4f6724f6645f08463e9b09009edd3ddd720739bf2a13af0f4bf22fea4b0f3": (
        "Beneficiary Led Construction only",
        [
            (
                "Prepare proof of land ownership and the documents requested for construction on your own land.",
                20,
            ),
            (
                "Submit your application to the urban local body or implementing agency, or register your demand through the Unified Web Portal.",
                20,
            ),
            (
                "The implementing agency checks your land documents, eligibility and building-plan details, subject to applicable exemptions.",
                21,
            ),
        ],
    ),
    "ab048f598c35c8db912a38c0bda29b7830e53f5bbf89e3a8436455f1a396f82c": (
        "Skill India Digital",
        [
            ("Register on Skill India Digital or the programme mobile app.", 24),
            (
                "Complete your profile and verify it through the mobile one-time password for e-KYC.",
                24,
            ),
            (
                "Use counselling to choose a course and training centre offering your preferred job role.",
                24,
            ),
        ],
    ),
}


def present(value):
    return isinstance(value, str) and value.strip().lower().rstrip(".") not in {
        "",
        "not specified in the available documents",
        "not specified",
        "n/a",
        "unknown",
    }


def application_routes(documents):
    routes = {}
    for doc in documents:
        field = json.loads(doc["fields"]).get("Application process", "")
        if doc["hash"] in GUIDES and doc["verification"] == "Official source":
            route, steps = GUIDES[doc["hash"]]
            if route not in routes or len(steps) > len(routes[route][1]):
                routes[route] = (doc, steps)
        elif present(field):
            routes[doc["filename"]] = (doc, [(field.strip(), None)])
    return routes


def application(documents, *, expanded=False):
    routes = application_routes(documents)
    if routes:
        with st.expander("How to apply", expanded=expanded):
            for route, (doc, steps) in routes.items():
                st.markdown("**" + route + "**")
                st.caption(
                    "Source: "
                    + doc["filename"]
                    + (" · " + doc["date"] if doc["date"] else "")
                )
                for i, (body, page) in enumerate(steps, 1):
                    st.markdown(f"**{i}. {body}**")
                    if page is not None:
                        printed, purpose, quotes = EVIDENCE[doc["hash"]][i - 1]
                        st.caption(purpose)
                        for quote in quotes:
                            st.markdown(f"> {quote}")
                        label = f"PDF viewer page {page} of {doc['pages']}"
                        if printed:
                            label += f" · printed page {printed}"
                        if doc["url"].startswith("https://"):
                            st.markdown(
                                f"[{label}]({doc['url'].split('#')[0]}#page={page})"
                            )
                        else:
                            st.caption(label)
                if route == "National Scholarship Portal":
                    st.link_button(
                        "Open National Scholarship Portal",
                        "https://scholarships.gov.in/",
                    )
