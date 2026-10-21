from langchain_core.messages import AIMessage, HumanMessage

from agents.graph import spotify_agent


def run_cli():
    print('Spotify-GPT Ready! Ask anything about your Spotify history (type exit to quit).')
    history = []

    while True:
        question = input('\nYou: ').strip()
        if not question:
            continue
        if question.lower() in ('exit', 'quit', 'q'):
            print('Catch you on the next track!')
            break

        result = spotify_agent.invoke({
            'user_question': question,
            'messages': history,
        })
        answer = result.get('final_response', '')
        print(f'\nSpotify-GPT:\n{answer}')

        history.append(HumanMessage(content=question))
        history.append(AIMessage(content=answer))


if __name__ == '__main__':
    run_cli()
