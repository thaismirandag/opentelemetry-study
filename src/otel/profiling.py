# Profiling permite identificar funções lentas e gargalos de performance
# Os dados são integrados com OpenTelemetry para visualização no Azure Monitor

import cProfile
import pstats
import io
import json
from typing import Optional, Dict, Any
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from opentelemetry.trace import get_current_span
import config


def get_profiling_enabled():
    """Obtém o valor de PROFILING_ENABLED do config"""
    return getattr(config, 'PROFILING_ENABLED', False)

def get_profiling_top_functions():
    """Obtém o valor de PROFILING_TOP_FUNCTIONS do config"""
    return getattr(config, 'PROFILING_TOP_FUNCTIONS', 5)


class ProfilingMiddleware(BaseHTTPMiddleware):
    """
    Middleware que profila cada requisição usando cProfile
    e adiciona os dados de profiling aos spans do OpenTelemetry
    """
    
    async def dispatch(self, request: Request, call_next):
        """
        Intercepta requisições, executa profiling e adiciona dados ao span
        """
        # Se profiling não estiver habilitado, apenas passa a requisição
        if not get_profiling_enabled():
            return await call_next(request)
        
        # Criar profiler
        profiler = cProfile.Profile()
        
        # Iniciar profiling
        profiler.enable()
        
        try:
            # Executar a requisição
            response = await call_next(request)
        finally:
            # Parar profiling
            profiler.disable()
            
            # Extrair estatísticas e adicionar ao span
            self._add_profiling_to_span(profiler)
        
        return response
    
    def _add_profiling_to_span(self, profiler: cProfile.Profile):
        """
        Extrai estatísticas do profiler e adiciona ao span atual do OpenTelemetry
        """
        try:
            # Obter span atual
            span = get_current_span()
            
            # Verificar se o span é válido
            if not span or not span.is_recording():
                return
            
            # Criar objeto de estatísticas
            stats_stream = io.StringIO()
            stats = pstats.Stats(profiler, stream=stats_stream)
            
            # Obter estatísticas totais
            total_time = stats.total_tt  # Tempo total (wall clock time)
            total_calls = stats.total_calls  # Total de chamadas de função
            
            # Adicionar atributos básicos ao span
            span.set_attribute("profiling.total_time", total_time)
            span.set_attribute("profiling.total_calls", total_calls)
            
            # Extrair top N funções mais lentas
            top_functions = self._extract_top_functions(stats, get_profiling_top_functions())
            
            # Adicionar top funções como JSON
            if top_functions:
                span.set_attribute("profiling.top_functions", json.dumps(top_functions))
            
            # Calcular tempo próprio (self time) - tempo sem subchamadas
            self_time = self._calculate_self_time(stats)
            span.set_attribute("profiling.self_time", self_time)
            
            # Adicionar métricas de profiling (se disponível)
            self._record_profiling_metrics(total_time, total_calls, self_time)
            
        except Exception:
            pass
    
    def _extract_top_functions(self, stats: pstats.Stats, top_n: int) -> list:
        """
        Extrai as top N funções mais lentas do profiling
        """
        top_functions = []
        
        try:
            # Ordenar por tempo cumulativo (total time)
            stats.sort_stats('cumulative')
            
            # Obter estatísticas como string e parsear
            stats_stream = io.StringIO()
            stats.print_stats(top_n, stream=stats_stream)
            stats_output = stats_stream.getvalue()
            
            # Parsear linhas de estatísticas
            lines = stats_output.split('\n')
            
            # Pular cabeçalho (primeiras 5 linhas)
            for line in lines[5:5+top_n]:
                if not line.strip():
                    continue
                
                # Parsear linha de estatística
                # Formato: ncalls  tottime  percall  cumtime  percall filename:lineno(function)
                parts = line.split()
                if len(parts) >= 6:
                    try:
                        ncalls = parts[0] if parts[0] != 'ncalls' else '0'
                        tottime = float(parts[1]) if parts[1] != 'tottime' else 0.0
                        cumtime = float(parts[3]) if len(parts) > 3 and parts[3] != 'cumtime' else 0.0
                        
                        # Extrair nome da função (última parte)
                        function_name = parts[-1] if parts else "unknown"
                        
                        top_functions.append({
                            "function": function_name,
                            "ncalls": ncalls,
                            "tottime": tottime,
                            "cumtime": cumtime
                        })
                    except (ValueError, IndexError):
                        continue
        except Exception:
            # Em caso de erro no parsing, retornar lista vazia
            pass
        
        return top_functions
    
    def _calculate_self_time(self, stats: pstats.Stats) -> float:
        """
        Calcula o tempo próprio (self time) - tempo sem subchamadas
        """
        try:
            return stats.total_tt
        except Exception:
            return 0.0
    
    def _record_profiling_metrics(self, total_time: float, total_calls: int, self_time: float):
        """
        Registra métricas de profiling (se o módulo de métricas estiver disponível)
        """
        try:
            # Importar métricas de profiling (será criado em metrics.py)
            from otel.metrics import (
                profiling_cpu_time_histogram,
                profiling_function_calls_counter
            )
            
            # Registrar tempo de CPU
            profiling_cpu_time_histogram.record(
                total_time,
                {"app": config.APP_NAME}
            )
            
            # Registrar número de chamadas
            profiling_function_calls_counter.add(
                total_calls,
                {"app": config.APP_NAME}
            )
        except ImportError:
            pass

