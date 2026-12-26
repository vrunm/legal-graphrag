"""Retrieval questions on the sample contracts. Written by the AI assistant that built this project, after
seeing the parser's output, so they may favour it. Not checked by a lawyer.

Each entry: (contract, question, [a snippet from every passage a full answer needs]). "links" says whether the
answer depends on a cross-reference or definition.
"""
QUESTIONS = [
    ("consulting", "Can the consultant's own earlier inventions be used, and what rights does the company get?",
     ["Subject to Section 3.1, Consultant agrees", "Consultant agrees that all right, title, and interest"], True),
    ("consulting", "How can either side end the agreement, and how must that notice be delivered?",
     ["Either Party may terminate this Agreement, with or without cause", "shall be deemed given (i) if delivered personally"], True),
    ("consulting", "What must be handed back when the engagement ends, including written records?",
     ["Return of Company Materials", "Consultant agrees to keep and maintain adequate"], True),
    ("consulting", "Can the company end the contract without notice?",
     ["The Company may terminate this Agreement immediately"], False),
    ("ip_agreement", "Who protects HERC against trademark infringement claims, and what procedure applies to such claims?",
     ["HSI shall defend, indemnify and hold HERC harmless", "All claims for indemnification under Section 5.2"], True),
    ("ip_agreement", "When must HERC indemnify THC and HSI, and what is carved out?",
     ["Except as provided in Section 5.2, HERC shall defend", "HSI shall defend, indemnify and hold HERC harmless"], True),
    ("ip_agreement", "Do any outsiders get rights under this contract?",
     ["nothing contained in this Agreement shall be construed to create any third-party"], False),
    ("ip_agreement", "Who decides whether to act on a suspected infringement of the marks?",
     ["HERC shall promptly notify HSI"], False),
    ("endorsement_golf", "How long does the deal last and how can it be extended?",
     ["continue for an initial period of five (5) years", "The Company may renew this Agreement"], True),
    ("endorsement_golf", "What happens to the professional's image and unsold stock after it ends?",
     ["The Company shall cease use of the name"], False),
    ("endorsement_golf", "Does the agreement end if the professional becomes disabled?",
     ["terminate automatically if the Professional dies"], False),
    ("endorsement_teardrop", "What endorsement rights are kept back from TPC, and what was granted?",
     ["retain all rights in and to the Ogle Endorsement", "GRANT OF ENDORSEMENT RIGHTS"], True),
    ("endorsement_teardrop", "What are the tournament bonuses paid on top of the yearly fee?",
     ["TOURNAMENT BONUSES. In addition to the Retainer Fee", "In consideration of the rights and benefits granted to TPC"], True),
    ("endorsement_teardrop", "Where must the player use the endorsed club?",
     ["whenever he is playing competitive golf"], False),
    ("content_license", "Does the licensee get first refusal on new films?",
     ["Licensor shall give Licensee the first right of negotiation"], False),
    ("content_license", "Who keeps the money from adverts shown on the service?",
     ["entitled to retain all revenues resulting from the sale of Advertising"], False),
    ("outsourcing", "Which terms are borrowed from another agreement?",
     ["shall be incorporated by reference into and form an integral part"], False),
    ("outsourcing", "What happens if orders to one supplier fall short of the agreed share?",
     ["is not consistent with the", "the Parties agree to the outsource model"], True),
]
