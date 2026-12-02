import json
from html.parser import HTMLParser
import requests
import genanki

api_test = True


class DictHTMLParser(HTMLParser):
  def handle_starttag(self, tag, attrs):
    self.within_tag: bool = False
    self.str_builder: list[str] = []

    if tag != "a" and tag != "b" and tag != "i":
      self.within_tag = True

  def handle_endtag(self, tag):
    self.within_tag = False

  def handle_data(self, data):
    if self.within_tag == False:
      self.str_builder.append(data)
  
  def __str__(self):
    str_out = "".join(self.str_builder).strip()
    self.str_builder = []
    return str_out


html_parser = DictHTMLParser()


class Definition:
  def __init__(self, text: str, examples: list[str]):
    self.text = text
    self.examples: list[str] = []
    for e in examples:
      self.examples.append(e)

  def clean_html(self, str_in: str) -> str:
    html_parser.feed(str_in)
    str_out = str(html_parser)
    html_parser.reset()
    return str_out


class DefinitionList:
  def __init__(self, definitions_raw: list[dict[str, str]], part_of_speech: str):
    self.part_of_speech: str = part_of_speech
    self.definitions: list[Definition] = []
    self.current_index: int = 0

    for d in definitions_raw:
      examples = []

      try:
        examples = d["parsedExamples"]
      except KeyError:
        examples = []
      
      if d["definition"] != "":
        new_definition = Definition(d["definition"], examples)
        self.definitions.append(new_definition)
  
  def __iter__(self) -> DefinitionList:
    return self
  
  def __next__(self) -> PartsOfSpeech:
    if self.current_index < len(self.definitions):
      definition_out = self.definitions[self.current_index]
      self.current_index += 1
      return definition_out
    else:
      raise StopIteration


class PartsOfSpeech:
  def __init__(self, word: str):
    self.word = word
    self.parts_of_speech: dict[str, DefinitionList] = {}
    self.current_index: int = 0
  
  def add_part_of_speech(self, definitions: dict):
    part_of_speech = definitions["partOfSpeech"]
    definitions_raw = definitions["definitions"]
    definition_list = DefinitionList(definitions_raw, part_of_speech)
    self.parts_of_speech[part_of_speech] = definition_list
  
  def __iter__(self) -> PartsOfSpeech:
    return self
  
  def __next__(self) -> DefinitionList:
    if len(self.parts_of_speech) > 0:
      return self.parts_of_speech.popitem()[1]
    else:
      raise StopIteration
  
  def __str__(self):
    str_list = []
    str_list.append(self.word)
    for part_name, part_def_list in self.parts_of_speech.items():
      str_list.append(part_name)
      for d in part_def_list:
        str_list.append(d.text)
        examples = "\t" + "\n\t".join(d.examples)
        str_list.append(examples)
    #print(str(str_list))
    return "\n".join(str_list)


class AllDefinitions:
  def add(self, word: str, word_data: dict[str, str]):
    self.full_definitions: list[PartsOfSpeech] = []
    self.current_index: int = 0

    en_definitions = word_data["en"]
    parts_of_speech = PartsOfSpeech(word)

    for d in en_definitions:
      parts_of_speech.add_part_of_speech(d)

    self.full_definitions.append(parts_of_speech)

  def __iter__(self) -> AllDefinitions:
    return self
  
  def __next__(self) -> PartsOfSpeech:
    if self.current_index < len(self.full_definitions):
      parts_of_speech_out = self.full_definitions[self.current_index]
      self.current_index += 1
      return parts_of_speech_out
    else:
      raise StopIteration
  
  def __str__(self) -> str:
    str_list = []
    for parts_of_speech in self.full_definitions:
      str_list.append(str(parts_of_speech))
    return "\n".join(str_list)


def clean_word(word_in: str) -> str:
  word_out = word_in.lower()
  word_out = word_out.rstrip("()/\\\n\t[];:")
  return word_out


def get_word_list(word_list_file: str) -> list[str]:
  f = open(word_list_file)

  word_list: list[str] = []
  eof = False
  while eof == False:
    word = f.readline()
    if word == "":
      eof = True
    else:
      word = clean_word(word)
      word_list.append(word)
  f.close()
  return word_list


def get_definitions(word_list: list[str]) -> AllDefinitions:
  s = requests.Session()
  req_url = "https://en.wiktionary.org/api/rest_v1/page/definition/"
  definitions = AllDefinitions()

  for word in word_list:
    rsp = s.get(req_url, params={term: word})
    
    word_data = json.loads(rsp)
    definitions.add(word, word_data)

  return definitions
  

def get_definitions_from_api_test() -> AllDefinitions:
  definitions = AllDefinitions()

  with open("api_test.txt") as f:
    rsp = f.read()

    word_data = json.loads(rsp)
    definitions.add("regiment", word_data)
  
  return definitions


def format_definition_list(definitions: list[Definition]) -> str:
  def_html_list = map(lambda d: f"<li>{d.text}</li>", definitions)
  html_list_str = "".join(def_html_list)
  return f"<ol>{html_list_str}</ol>"


# definitions is of type
def generate_cards(all_definitions: AllDefinitions, deck_name: string):
  notes = []

  card_model = genanki.Model(
    1482799557,
    "English Word Model",
    fields=[
      {"name": "Question"},
      {"name": "Answer"}
    ],
    templates=[
      {
        "name": "English Word Definition",
        "qfmt": "{{Question}}",
        "afmt": "{{FrontSide}}<hr id=\"answer\">{{Answer}}"
      }
    ]
  )

  deck = genanki.Deck(
    1714298500,
    "English Word Definitions"
  )

  for parts_of_speech in all_definitions:
    word = parts_of_speech.word

    for definition_list in parts_of_speech:
      question = f"<h1>{word}</h1><h2>{definition_list.part_of_speech}</h2>"
      answer = format_definition_list(definition_list.definitions)

      new_note = genanki.Note(
        model=card_model,
        fields=[question, answer]
      )

      deck.add_note(new_note)
  
  genanki.Package(deck).write_to_file("english_words.apkg")


def take_input():
  print("=== Convert lists of English words to Anki cards containing dictionary definitions. ===")
  print("Definitions sourced from Wiktionary.")

  if (api_test):
    word_list_file = "test.txt"
    deck_name = ""
  else:
    word_list_file = input("Enter file name for the list of words: ")
    deck_name = input("Enter name for deck: ")

  # Output an array of all of the relevant words
  word_list = get_word_list(word_list_file)
  # Use the word list to get the definitions from Wiktionary.
  # Outputs an array containing words and definitions together
  if (api_test):
    definitions = get_definitions_from_api_test()
  else:
    definitions = get_definitions(word_list)
  
  # Use the previous output to generate Anki cards and write them to file
  generate_cards(definitions, deck_name)

  #print(str(definitions))

take_input()