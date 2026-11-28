
from softsystem97.portal.specialty_workspace import prepare

no_cache = 1

def get_context(context):
    return prepare(context, "CYBER")
