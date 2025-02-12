from transformers import T5ForConditionalGeneration, T5Tokenizer

# Load T5 model and tokenizer
model_name = "t5-small"  # You can use "t5-base" for better quality
tokenizer = T5Tokenizer.from_pretrained(model_name)
model = T5ForConditionalGeneration.from_pretrained(model_name)

def summarize_text(text, max_length=100):
    input_text = "summarize: " + text
    inputs = tokenizer.encode(input_text, return_tensors="pt", max_length=512, truncation=True)
    
    summary_ids = model.generate(inputs, max_length=max_length, min_length=30, length_penalty=2.0, num_beams=4, early_stopping=True)
    
    summary = tokenizer.decode(summary_ids[0], skip_special_tokens=True)
    return summary

# Example usage
job_description = """We are looking for a frontend developer with experience in React and JavaScript. 
You will be responsible for designing, developing, and maintaining web applications. 
The ideal candidate should have 3+ years of experience and knowledge of Redux and Tailwind CSS."""

summary = summarize_text(job_description)
print("📌 Job Summary:", summary)
