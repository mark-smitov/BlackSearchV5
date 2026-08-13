from importlib import import_module

from spinner import run_with_spinner

COMMANDS = {
    "1": "analyzes.analyse_phone",
    "2": "analyzes.analyse_email",
    "3": "analyzes.analyse_domain",
    "4": "analyzes.analyse_dns",
    "6": "analyzes.analyse_ip",
    "7": "analyzes.analyse_photo",
    "8": "searches.search_maigret",
    "9": "searches.search_holehe",
    "10": "searches.search_inn",
    "11": "searches.search_company",
    "12": "searches.search_fio",
    "13": "searches.search_kpp",
    "14": "searches.search_ogrn",
    "15": "searches.search_vk",
    "16": "searches.search_google",
    "17": "searches.github",
    "18": "searches.search_localdb",
    "19": "searches.search_okved",
    "20": "searches.search_bankcard",
    "21": "searches.search_coords",
    "22": "searches.search_court",
    "23": "searches.search_subdomains",
    "24": "searches.ai_search",
    "25": "Utils.report_html",
    "26": "Utils.report_pdf",
    "27": "Utils.ai_chat",
}


def run_command(code: str) -> bool:
    module_path = COMMANDS.get(code)
    if not module_path:
        return False
    module = import_module(module_path)
    run_with_spinner(module.run, "Выполняется поиск")
    return True
