# Using Local Ollama Models

To use local Ollama models instead of cloud APIs, set these environment variables:

## Basic Ollama Configuration

```bash
# Enable Ollama usage
USE_OLLAMA=true

# Specify the Ollama model to use (default is qwen3-coder:30b as requested)
OLLAMA_MODEL=qwen3-coder:30b

# Ollama host (default is http://localhost:11434)  
OLLAMA_HOST=http://localhost:11434

# LLM generation parameters
OLLAMA_TEMPERATURE=0.7
OLLAMA_MAX_TOKENS=2000
```

## Usage Examples

1. **Start Ollama Service**
   ```bash
   # Make sure Ollama is running
   ollama serve
   ```

2. **Verify the Model is Available**
   ```bash
   ollama list
   ```

3. **Run the Application**
   ```bash
   # Export the configuration
   export USE_OLLAMA=true
   export OLLAMA_MODEL=qwen3-coder:30b
   export OLLAMA_TEMPERATURE=0.7
   
   # Start the application
   npm run dev
   ```

## How It Works

When `USE_OLLAMA=true` is set:
- All DSPy modules will automatically use Ollama instead of cloud APIs
- The system uses the `qwen3-coder:30b` model as specified
- The system detects Ollama availability at runtime
- Falls back to cloud API if Ollama is unavailable
- Maintains consistent interfaces and functionality across providers