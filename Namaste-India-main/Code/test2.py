from transformers import MarianMTModel, MarianTokenizer

model_name = "Helsinki-NLP/opus-mt-sa-en"

# Load tokenizer and model (downloads automatically if not present locally)
tokenizer = MarianTokenizer.from_pretrained(model_name)
model = MarianMTModel.from_pretrained(model_name)


devanagari_terms = [
    "व्याधि-विनिश्चयः",
    "विकारः",
    "दोषवैषम्यम्",
    "वातव्याधिः",
    "दोषावस्था (वात)",
    "वातसञ्चयः",
    "वातवृद्धिः",
    "वातप्रकोपः",
    "प्राणवातकोपः",
    "उदानवातकोपः",
    "व्यानवातकोपः",
    "समानवातकोपः",
    "अपानवातकोपः",
    "वातप्रसरणम्"
]

# Tokenize and translate
inputs = tokenizer(devanagari_terms, return_tensors="pt", padding=True)
translated_tokens = model.generate(**inputs)

# Decode translations
translations = [tokenizer.decode(t, skip_special_tokens=True) for t in translated_tokens]

# Print results
for original, translation in zip(devanagari_terms, translations):
    print(f"{original} → {translation}")