# ADR-0006: Leitura de Temperatura da CPU em User-Space sem Driver Ring-0 Próprio

- **Status:** Aceito
- **Data:** 2026-11-21
- **Decisores:** Mantenedores do `wintop`

---

## 1. Contexto e Problema

Diferentemente do Linux (que expõe temperaturas via `/sys/class/hwmon/`), o Windows 10/11 não oferece uma API padrão confiável em *Modo Usuário (Ring-3)* para leitura de temperatura da CPU:
- Registradores físicos como `MSR 0x19C` (Intel) e o barramento `SMU 0x00059800` (AMD Ryzen) exigem privilégios de kernel (*Ring-0*);
- O contador nativo ACPI (`\Thermal Zone Information(*)\Temperature` via `pdh.dll`) depende de a BIOS da placa-mãe expor zonas térmicas, retornando `PDH_NO_DATA` (`0x800007D5`) na grande maioria das placas-mãe desktop modernas;
- Distribuir um driver de kernel próprio (`.sys`) esbarra na exigência de certificado **EV / WHQL da Microsoft** para Secure Boot no Windows 11, além de riscos críticos de segurança (como vulnerabilidades que levaram ao bloqueio de drivers antigos como `WinRing0` pelo Microsoft Defender).

---

## 2. Decisão

1. **Regra de Negócio — Zero Driver Ring-0 Próprio:**
   - O `wintop` **nunca** distribuirá, instalará ou carregará drivers de kernel (`.sys`) próprios. Toda coleta térmica da CPU permanece em **User-Space (*Ring-3*)**.
2. **Leitura Universal em Cascata (`_WindowsCpuTempReader`, `~0,001 ms`):**
   - Consultar em ordem de prioridade exclusivamente mecanismos sem privilégio de kernel:
     1. **Arquivo `.sensor` customizado (`cpu_temp_file` no `config.toml`):** leitura enxuta de 64 bytes em texto simples (compatível com scripts de automação e plugins);
     2. **Core Temp Shared Memory:** consulta `CoreTempMappingObjectEx` (versões modernas) e `CoreTempMappingObject`, com conversão `ucFahrenheit` e cálculo `TjMax - valor` quando `ucDeltaToTjMax` estiver ativo;
     3. **HWiNFO64 Shared Memory (`Global\HWiNFO_SENS_SM2`):** valida assinatura *little-endian* `b"SiWH"` (`'HWiS'`), lê sensores `SENSOR_TYPE_TEMP (1)` checando `szLabelOrig` (`base + 12`) e `szLabelUser` (`base + 140`) em UTF-8, priorizando `Tctl/Tdie` / `CPU Package` e excluindo entradas de GPU;
     4. **MSI Afterburner Shared Memory (`MAHMSharedMemory`):** valida assinatura *little-endian* `b"MHAM"` (`'MAHM'`), lê `dwSrcId == 0x80` (`MONITORING_SOURCE_ID_CPU_TEMPERATURE`) no offset exato **`base + 1320`** da struct `MAHM_SHARED_MEMORY_ENTRY`, com fallback para `szLocalizedSrcName` (ex.: `"Temperatura da CPU"` em PT-BR);
     5. **AIDA64 Shared Memory (`AIDA64_SensorValues`):** parsing leve de tags `<id>TCPU</id>` / `<id>TCC</id>` / `<id>TCPUPKG</id>`;
     6. **Zona Térmica ACPI Nativa (`pdh.dll`):** `\Thermal Zone Information(*)\Temperature` convertida de Kelvin para Celsius.
3. **Mapeamento Seguro e Degradação Graciosa:**
   - Usar `map_size=0` em `MapViewOfFile` para mapear exatamente o tamanho real da seção sem falhas de acesso.
   - Se nenhuma fonte estiver disponível no momento, exibir `🌡 N/D` no painel de CPU sem lançar exceções nem impactar o loop.
4. **Ferramenta de Diagnóstico Sob Demanda (`--diag-temp`):**
   - Fornecer a flag CLI `uv run wintop --diag-temp` (custo zero no loop normal) para listar o estado de todas as 6 fontes, detectando inclusive `ERROR_ACCESS_DENIED` (quando o app de monitoramento roda elevado e o terminal não) e `PDH_NO_DATA`.

---

## 3. Alternativas Consideradas

- **Consultar temperatura via WMI (`MSAcpi_ThermalZoneTemperature` ou `root\OpenHardwareMonitor`):** Proibido pelo [ADR-0001](./0001-escopo-windows-nativo-somente-leitura-e-orcamento-de-recursos.md) por latência, overhead COM/WMI e aumento de consumo de RAM/CPU.
- **Integrar driver `WinRing0` ou empacotar binários C# de terceiros:** Descartado pelos riscos de segurança, detecção por antivírus e quebra da regra de stack mínima em Python.

---

## 4. Consequências

### Positivas
- Latência praticamente nula (`~0,001 ms` por ciclo) e zero risco de tela azul (BSOD) ou conflito de driver.
- Compatibilidade imediata com os 4 utilitários de monitoramento mais populares do Windows (Core Temp, HWiNFO64, MSI Afterburner e AIDA64) + notebooks com suporte ACPI + arquivos `.sensor`.
- Autodiagnóstico claro via `--diag-temp`.

### Negativas / Trade-offs
- Em desktops cuja BIOS não expõe ACPI Thermal Zone, o usuário precisa manter um software com driver Ring-0 assinado (como MSI Afterburner, HWiNFO64 ou Core Temp) aberto em segundo plano para visualizar a temperatura da CPU (`🌡 XX°C`); caso contrário, o painel exibirá `🌡 N/D`.

---

## 5. Referências e Pontos no Código

- `_WindowsCpuTempReader` e `diagnose_sources`: [`collectors.py`](../../collectors.py)
- `_run_temp_diagnostic` e flag `--diag-temp`: [`main.py`](../../main.py)
- Chave `cpu_temp_file`: [`config.py`](../../config.py), [`config.toml`](../../config.toml)
