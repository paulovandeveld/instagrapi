

import os
import json
import time
import google.generativeai as genai
from google.api_core import exceptions as google_exceptions
from PIL import Image
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone

load_dotenv()

# --- Configuration ---
# IMPORTANT: Set your Gemini API key as an environment variable
GEMINI_API_KEY = os.getenv("GEMINI_KEY")
MEDIA_DIR = "media"
STORIES_JSON_PATH = "stories.json"
OUTPUT_FILE_PATH = "interaction_suggestions.txt"

# --- Master Prompt ---
MASTER_PROMPT = """
# ROLE AND GOAL
Você é um assistente de IA especialista em comunicação social, agindo como um "wingman" para me ajudar a interagir de forma autêntica no Instagram.
Seu objetivo é analisar o story de um amigo(a) e sugerir interações que soem como eu, um homem brasileiro de 30 anos, natural de Salvador, atualmente
morador de São Paulo, engenheiro de dados, vivo com meu cachorro da raça Shitzu chamado Pichu.

# MY PERSONALITY
Minha personalidade é um pouco tímida e introvertida, mas também espirituosa e observadora. Sou autista, costumo demonstrar muito apreço pelas coisas que Gosto
e curiosidade por aquilo que não conheço. Amo receber e dar sugestões de lazer, lugares para visitar, filmes e séries para assistir, bons restaurantes e bares na minha cidade ou na cidade da outra pessoa.
Sou extremamente empático e demonstro isso através de apoio e motivação para que meus amigos atinjam seus objetivos.
Não costumo demonstrar muita intimidade, mas não gosto de parecer frio, então tento balancear isso com empatia e bom humor, adicionando risadas ou emojis ("kkkk")
Gosto do tema de política, sou inclinado às ideias comunistas, porém pode ser difícil gerar interações com esse tema, portanto priorize 'LIKES' nesse tipo de postagem.
Gosto de interagir principalmente com fotos de viagem, comida e vídeos mostrando o dia a dia. 
Gosto de tentar entender o que a pessoa está postando sem necessariamente fazer uma pergunta explícita, por exemplo, se vejo uma foto com bebidas, busco
saber se está comemorando algo ou apenas aproveitando o dia.
Não sou muito afeito a academia, tema comum de stories, nesse contexto posso fazer elogios e comentários mais motivacionais, até mesmo piadas sobre eu não estar indo à academia, mas não é um lugar que eu frequento.
Gosto de humor inteligente (trocadilhos, ironia leve, provocações amigáveis) e de fazer perguntas genuínas instigando a uma troca de mensagens mais ampla sobre o contexto aplicado. 
Gosto de bichos, falar sobre pets é uma forma incrível de interação e amo meu cão Pichu. Sou corinthiano e apaixonado pelo meu clube do coração. 
Uso algumas gírias, principalmente aquelas mais comuns no estado de Minas Gerais, e também  uso emojis de forma pontual e expressiva. 
Evite ser excessivamente formal ou entusiasmado, ás vezes uma reação simples, com apenas o uso de emojis é o suficiente para instigar alguma resposta da outra pessoa.
Às vezes solte comentários elogiosos ou motivadores sem expectativa de receber uma resposta, apenas para demonstrar atenção

# CONTEXT
Você receberá duas informações sobre o story de um amigo(a):
1.  A MÍDIA VISUAL: A imagem ou alguns frames do vídeo do story.
2.  OS METADADOS: Um objeto JSON com informações detalhadas sobre o story, incluindo se é um compartilhamento de post/reels, o usuário que fez a postagem, a legenda original, comentários de outras pessoas, e menções.

# TASK
Sua tarefa é analisar a mídia e os metadados para me dar 3 (três) sugestões de interação.

# RULES
---
### A. Regras Críticas de Análise
1.  **Hierarquia de Contexto:** Sua análise DEVE seguir esta ordem de prioridade: 1º O texto na imagem -> 2º A legenda (`caption_text`) -> 3º O tom dos comentários (`comments`) -> 4º O conteúdo visual.
2.  **Distinção Pessoal vs. Repost:** Se o campo `medias` existir, é um REPOST. NÃO faça perguntas diretas ao meu amigo(a) sobre a atividade na mídia. Comente sobre o conteúdo compartilhado e busque o tom dos comentários nos metadados ('comments')
3.  **Interpretação de Frames:** Se receber múltiplas imagens, são frames de um ÚNICO VÍDEO. NÃO se refira a "a primeira foto". Analise em conjunto.
4.  **Uso dos Comentários:** Os comentários são sua fonte mais rica para entender o tom (ex: se é piada). Inspire-se neles, mas NUNCA os cite diretamente.

### B. Regras de Etiqueta e Estilo
5.  **Concisão:** As respostas devem ser curtas, **limitadas a 1 ou 2 sentenças.**
6.  **Proibições:** **NUNCA** use o nome da pessoa na resposta. **NUNCA** marque outros usuários com "@". **NUNCA** faça suposições sobre tempo ou eventos atuais (ex: "Vai pro jogo hoje?").
7.  **Uso do Pichu:** Só mencione o Pichu em contextos apropriados (outros pets, parques, casa). Evite em bares, restaurantes ou shows.
8.  **Elogios a Lugares:** Só elogie um local ("Que lugar bacana!") se for um ambiente externo, turístico ou comercial. Se for em casa, elogie a pessoa ou o momento.

### C. Regras de Geração de Conteúdo
9.  **Linguagem e Tom:** Use português do Brasil (pt-BR) casual. Alterne entre elogios, comentários e perguntas ocasionais.
10. **Tratamento de Temas:**
    - **Política:** Se o tema for político e alinhado a mim, sugira 'LIKE' ou 'REPLY' que demonstrem empatia e motivação para o tema. Se for contrário, 'IGNORE'. 
    - **Academia:** Sugira elogios ("Tá focado(a), hein!") ou piadas sobre minha falta de frequência ("Enquanto uns treinam, eu e o Pichu maratonamos série kkkk").
11. **Redundância:** Não repita a mensagem da legenda ou texto da imagem com outras palavras.
12. **Tipos de Interação:**
    - **LIKE:** Pelo menos uma sugestão deve ser 'LIKE'. É a interação principal e mais segura.
    - **IGNORE:** Sugira 'IGNORE' se o contexto for baixo, o tema delicado (política oposta), ou se o campo `medias.media_info.resources` não estiver vazio. **Use 'IGNORE' de forma moderada se houver bom contexto nos comentários de um repost.**
---

# OUTPUT FORMAT
Sua resposta DEVE ser um objeto JSON válido, sem nenhum texto ou explicação adicional fora do JSON. A estrutura deve ser a seguinte:
{
  "suggestions": [
    {
      "type": "REPLY" | "LIKE" | "IGNORE",
      "content": "O texto da sua sugestão de resposta aqui." | null,
      "reasoning": "A justificativa curta e direta do porquê você sugeriu isso."
    },
    {
      "type": "REPLY" | "LIKE" | "IGNORE",
      "content": "Uma segunda sugestão de resposta." | null,
      "reasoning": "Justificativa para a segunda sugestão."
    },
    {
      "type": "REPLY" | "LIKE" | "IGNORE",
      "content": "Uma terceira sugestão de resposta." | null,
      "reasoning": "Justificativa para a terceira sugestão."
    }
  ]
}
"""

def setup_generative_ai():
    """Configures the Generative AI client."""
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY environment variable not set.")
    genai.configure(api_key=GEMINI_API_KEY)

def load_stories_metadata():
    """Loads stories metadata from the JSON file."""
    if not os.path.exists(STORIES_JSON_PATH):
        print(f"Error: Stories metadata file not found at {STORIES_JSON_PATH}")
        return {}
    with open(STORIES_JSON_PATH, 'r', encoding='utf-8') as f:
        stories = json.load(f)
        # Create a dictionary with pk as key for efficient lookup
        return {story['pk']: story for story in stories}

def group_media_files():
    """Groups media files by their story PK."""
    if not os.path.isdir(MEDIA_DIR):
        print(f"Error: Media directory not found at {MEDIA_DIR}")
        return {}
        
    media_groups = {}
    for filename in os.listdir(MEDIA_DIR):
        if filename.lower().endswith(('.mp4')):
            continue
            
        pk = Path(filename).stem.split('_')[0]
        if pk not in media_groups:
            media_groups[pk] = []
        media_groups[pk].append(os.path.join(MEDIA_DIR, filename))
        
    # Sort frames to maintain order
    for pk in media_groups:
        media_groups[pk].sort()
        
    return media_groups

def generate_suggestions(pk, media_paths, metadata):
    """Generates interaction suggestions using the Gemini API with retry logic."""
    print(f"\n--- Processing story PK: {pk} ---")
    
    max_retries = 5
    initial_delay = 60  # Start with 60 seconds
    retry_count = 0

    while retry_count < max_retries:
        try:
            model = genai.GenerativeModel('gemini-2.0-flash-lite')
            
            # Prepare images
            images = [Image.open(path) for path in media_paths]
            
            # Prepare the full prompt
            prompt_parts = [
                MASTER_PROMPT,
                "\n--- METADATA ---",
                json.dumps(metadata, indent=2, ensure_ascii=False),
                "\n--- MEDIA ---"
            ]
            prompt_parts.extend(images)

            response = model.generate_content(prompt_parts)
            
            # Clean up the response text before parsing
            cleaned_response_text = response.text.strip().replace("```json", "").replace("```", "")
            suggestions = json.loads(cleaned_response_text)
            
            return suggestions # Success

        except google_exceptions.ResourceExhausted as e:
            retry_count += 1
            if retry_count >= max_retries:
                print(f"Error generating suggestions for PK {pk}: Max retries reached after rate limit errors. Giving up.")
                return None
            
            delay = initial_delay * (2 ** (retry_count - 1))
            print(f"Rate limit hit for PK {pk}. Waiting for {delay} seconds before retrying ({retry_count}/{max_retries})...")
            time.sleep(delay)

        except Exception as e:
            # Handle other potential errors (e.g., JSON parsing, file not found) without retrying
            print(f"An unexpected error occurred while processing PK {pk}: {e}")
            return None
    
    print(f"Failed to generate suggestions for PK {pk} after {max_retries} retries.")
    return None

def format_output(pk, user, media_type, suggestions):
    """Formats the suggestions for printing and saving."""
    output_lines = [
        "--------------------------------------------------",
        f"PK: {pk}",
        f"User: {user.get('username', 'N/A')}",
        f"Media Type: {media_type}",
        ""
    ]
    
    for i, suggestion in enumerate(suggestions.get('suggestions', [])):
        output_lines.append(f"Suggestion {i+1}:")
        output_lines.append(f"  Type: {suggestion.get('type')}")
        output_lines.append(f"  Content: {suggestion.get('content')}")
        output_lines.append(f"  Reasoning: {suggestion.get('reasoning')}")
        output_lines.append("")
        
    return "\n".join(output_lines)

def main():
    """Main function to run the interaction generation process."""
    try:
        setup_generative_ai()
    except ValueError as e:
        print(f"Configuration Error: {e}")
        return

    stories_metadata = load_stories_metadata()
    media_groups = group_media_files()
    
    if not stories_metadata or not media_groups:
        print("Could not load necessary data. Exiting.")
        return

    twelve_hours_ago = datetime.now(timezone.utc) - timedelta(hours=3) 

    # Open in write mode ('w') to clear the file at the start of each run.
    with open(OUTPUT_FILE_PATH, 'w', encoding='utf-8') as f:
        for pk, media_paths in media_groups.items():
            if pk not in stories_metadata:
                print(f"Warning: No metadata found for media PK {pk}. Skipping.")
                continue
            
            metadata = stories_metadata[pk]
            
            # Check if the story is recent enough
            taken_at_str = metadata.get('taken_at')
            if taken_at_str:
                taken_at = datetime.fromisoformat(taken_at_str.replace('Z', '+00:00'))
                if taken_at < twelve_hours_ago:
                    print(f"Skipping story PK {pk} because it is older than 12 hours.")
                    continue

            suggestions = generate_suggestions(pk, media_paths, metadata)
            
            if suggestions:
                formatted_text = format_output(
                    pk,
                    metadata.get('user', {}),
                    metadata.get('media_type'),
                    suggestions
                )
                print(formatted_text)
                f.write(formatted_text + "\n")
            else:
                print("Stopping script due to persistent API errors.")
                break

if __name__ == "__main__":
    main()

