from transformers import MBartForConditionalGeneration,MBart50TokenizerFast
import os

model_name="facebook/mbart-large-50-many-to-many-mmt"

#Model and Tokenizer for MBART-50 (Many to Many multilingual model)

tokenizer=MBart50TokenizerFast.from_pretrained(model_name)
model=MBartForConditionalGeneration.from_pretrained(model_name)

#mBART requires language codes for each translation 
LANGUAGE_CODES={
    "hindi":"hi_IN",
    "tamil":"ta_IN",
    "telugu":"te_IN",
    "english":"en_XX"
#We can add more language if needed 
}
def translate(text,src_lang,tgt_lang):
    if src_lang not in LANGUAGE_CODES or tgt_lang not in LANGUAGE_CODES:
        raise ValueError(f"Supported languages are : {','.join(LANGUAGE_CODES.keys())}")
    
    tokenizer.src_lang=LANGUAGE_CODES[src_lang]
    encoded = tokenizer(text,return_tensors='pt')
    generated_tokens = model.generate(
        **encoded,
        forced_bos_token_id=tokenizer.lang_code_to_id[LANGUAGE_CODES[tgt_lang]]
    )
    translation = tokenizer.batch_decode(generated_tokens,skip_special_tokens=True)[0]
    return translation

if __name__=="__main__":
    #Hindi to English
    print("Hindi to English:",translate("एक गाँव में एक किसान रहता था","hindi","english"))
    #Tamil to English 
    print("Tamil to English:",translate("தீமை தான் வெல்லும்","tamil","english"))
    #Telugu to English
    print("Telugu to English",translate("ప్రేమ అంటే కళ్ళతో చూడగలిగేది కాదు, హృదయంతో గ్రహించేది.","telugu","english"))
    #English to Tamil 
    print("English to Tamil:",translate("Your presence feels like home, even when I'm lost.","english","tamil"))
   #English to Hindi 
    print("English to Hindi:",translate("In your silence, I hear everything I ever needed to know.","english","hindi"))
    #English to Telugu 
    print("English to Telugu:",translate("You didn't change my world—you became it.","english","telugu"))
