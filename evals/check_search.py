"""Measures the RAG search: is the right paragraph in the top 3 results?"""
from app.tools.guidelines import search_guidelines

# (question, words that only the right paragraph has)
QUESTIONS = [
    ("I bought farm land in 2021 with a sale deed. Can I get PM-Kisan?",
     ["Sale Deed", "Transferees are not entitled"]),
    ("What happens if I give false information in the self declaration?",
     ["liable for recovery"]),
    # The real bot could not answer this one on 2 Jan 2027, with Groq and with Sarvam
    ("What happens if I give false information for PM-KISAN?", ["liable for recovery"]),
    ("In which months are the instalments paid?", ["April-July"]),
    ("साल में किस्त किन महीनों में आती है?", ["April-July"]),
    ("What is the rule for community owned land in Nagaland?", ["village council"]),
    ("नागालैंड में सामुदायिक ज़मीन के लिए क्या नियम है?", ["village council"]),
    ("My father died and his land is now in my name. Can I get the benefit?",
     ["inheritance resulting out of death", "succession due to death"]),
    ("वडिलांच्या मृत्यूनंतर जमीन माझ्या नावावर झाली. मला लाभ मिळेल का?",
     ["inheritance resulting out of death", "succession due to death"]),
    ("Where can I complain if there is a problem?", ["Grievance Redressal"]),
    ("तक्रार कुठे करायची?", ["Grievance Redressal"]),
    ("When is the next PM-KISAN instalment?", ["April-July"])
]


def main() -> None:
    """Run every question and print the score."""
    found = 0
    for question, right_words in QUESTIONS:
        chunks = search_guidelines(question, "pm-kisan")
        ranks = [
            rank
            for rank, chunk in enumerate(chunks, start=1)
            if any(words in chunk["text"] for words in right_words)
        ]
        found += bool(ranks)
        result = f"found at {ranks[0]}" if ranks else "NOT FOUND "
        print(f"{result} | {chunks[0]['score']:.3f} | {question}")
    print(f"\nRight paragraph in the top 5: {found} of {len(QUESTIONS)}")


if __name__ == "__main__":
    main()