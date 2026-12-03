from apps.backend.answer_generator import generate_answer
from rag.retrieval.search import retrieve


def main():
    question = "What should I check for high pump vibration?"

    documents = retrieve(
        query=question,
        limit=3,
    )

    print("\nRetrieved documents:")

    if not documents:
        print("No documents found.")
        return

    for number, document in enumerate(documents, start=1):
        print(f"\n[{number}] {document['citation']}")
        print(f"Score: {document['score']}")
        print(f"Text: {document['text']}")

    answer = generate_answer(
        question=question,
        documents=documents,
    )

    print("\nGenerated answer:")
    print(answer)


if __name__ == "__main__":
    main()