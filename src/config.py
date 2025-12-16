import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = os.getenv("APP_NAME", "app-a")
APP_URL_DESTINO = os.getenv("APP_URL_DESTINO", "")

# Simulação de problemas
APP_ERRORS = int(os.getenv("APP_ERRORS", "0"))  # Porcentagem de erro (0 a 100)
APP_LATENCY = int(os.getenv("APP_LATENCY", "0"))  # Tempo máximo de atraso (em ms)

OTLP_ENDPOINT = os.getenv("OTLP_ENDPOINT", "")

# Azure Monitor Application Insights - Connection String
AZURE_CONNECTION_STRING = os.getenv("AZURE_CONNECTION_STRING", "")

AZURE_MONITOR_ENABLED = os.getenv("AZURE_MONITOR_ENABLED", "true").lower() == "true"

# Configuração para habilitar/desabilitar profiling com cProfile
PROFILING_ENABLED = os.getenv("PROFILING_ENABLED", "false").lower() == "true"

# Número de funções top a reportar nos atributos de profiling
PROFILING_TOP_FUNCTIONS = int(os.getenv("PROFILING_TOP_FUNCTIONS", "5"))
