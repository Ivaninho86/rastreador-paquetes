// Translations for Spanish and Portuguese

export const translations = {
  es: {
    // Onboarding
    onboarding_title: 'Protocolos Médicos 2026',
    onboarding_subtitle: 'Guías de urgencias, tests con IA y certificados oficiales.',
    select_language: 'Selecciona tu idioma',
    start_free: 'Empezar Gratis',
    
    // Auth
    login: 'Iniciar Sesión',
    register: 'Registrarse',
    email: 'Correo electrónico',
    password: 'Contraseña',
    name: 'Nombre completo',
    confirm_password: 'Confirmar contraseña',
    forgot_password: '¿Olvidaste tu contraseña?',
    no_account: '¿No tienes cuenta?',
    have_account: '¿Ya tienes cuenta?',
    logging_in: 'Iniciando sesión...',
    registering: 'Registrando...',
    
    // Home
    welcome: 'Bienvenido',
    home_subtitle: 'Protocolos de urgencias 2026',
    quick_access: 'Acceso Rápido',
    your_progress: 'Tu Progreso',
    protocols_completed: 'protocolos completados',
    continue_learning: 'Continuar Aprendiendo',
    
    // Protocols
    protocols: 'Protocolos',
    all_protocols: 'Todos los Protocolos',
    search_protocols: 'Buscar protocolos...',
    premium_content: 'Contenido Premium',
    premium_required: 'Se requiere suscripción Premium',
    upgrade_to_access: 'Actualiza tu plan para acceder',
    mark_complete: 'Marcar como Completado',
    completed: 'Completado',
    take_test: 'Realizar Test',
    
    // Quiz
    quiz: 'Test de Conocimientos',
    generating_quiz: 'Generando preguntas con IA...',
    question: 'Pregunta',
    of: 'de',
    submit_answers: 'Enviar Respuestas',
    your_score: 'Tu Puntuación',
    passed: '¡Aprobado!',
    failed: 'No Aprobado',
    correct_answers: 'respuestas correctas',
    retry_quiz: 'Intentar de Nuevo',
    back_to_protocol: 'Volver al Protocolo',
    
    // Profile
    profile: 'Perfil',
    my_account: 'Mi Cuenta',
    subscription: 'Suscripción',
    free_plan: 'Plan Gratuito',
    premium_plan: 'Plan Premium',
    upgrade_premium: 'Actualizar a Premium',
    cancel_subscription: 'Cancelar Suscripción',
    language_settings: 'Idioma',
    logout: 'Cerrar Sesión',
    statistics: 'Estadísticas',
    best_score: 'Mejor puntuación',
    
    // Categories
    category_resuscitation: 'Resucitación',
    category_triage: 'Triaje',
    category_critical_care: 'Cuidados Críticos',
    category_neurology: 'Neurología',
    category_trauma: 'Trauma',
    category_cardiology: 'Cardiología',
    category_airway: 'Vía Aérea',
    
    // Errors
    error: 'Error',
    try_again: 'Intentar de nuevo',
    loading: 'Cargando...',
  },
  pt: {
    // Onboarding
    onboarding_title: 'Protocolos Médicos 2026',
    onboarding_subtitle: 'Guias de emergência, testes com IA e certificados oficiais.',
    select_language: 'Selecione seu idioma',
    start_free: 'Começar Grátis',
    
    // Auth
    login: 'Entrar',
    register: 'Cadastrar',
    email: 'E-mail',
    password: 'Senha',
    name: 'Nome completo',
    confirm_password: 'Confirmar senha',
    forgot_password: 'Esqueceu a senha?',
    no_account: 'Não tem conta?',
    have_account: 'Já tem conta?',
    logging_in: 'Entrando...',
    registering: 'Cadastrando...',
    
    // Home
    welcome: 'Bem-vindo',
    home_subtitle: 'Protocolos de emergência 2026',
    quick_access: 'Acesso Rápido',
    your_progress: 'Seu Progresso',
    protocols_completed: 'protocolos completos',
    continue_learning: 'Continuar Aprendendo',
    
    // Protocols
    protocols: 'Protocolos',
    all_protocols: 'Todos os Protocolos',
    search_protocols: 'Buscar protocolos...',
    premium_content: 'Conteúdo Premium',
    premium_required: 'Assinatura Premium necessária',
    upgrade_to_access: 'Atualize seu plano para acessar',
    mark_complete: 'Marcar como Completo',
    completed: 'Completo',
    take_test: 'Fazer Teste',
    
    // Quiz
    quiz: 'Teste de Conhecimentos',
    generating_quiz: 'Gerando perguntas com IA...',
    question: 'Pergunta',
    of: 'de',
    submit_answers: 'Enviar Respostas',
    your_score: 'Sua Pontuação',
    passed: 'Aprovado!',
    failed: 'Não Aprovado',
    correct_answers: 'respostas corretas',
    retry_quiz: 'Tentar Novamente',
    back_to_protocol: 'Voltar ao Protocolo',
    
    // Profile
    profile: 'Perfil',
    my_account: 'Minha Conta',
    subscription: 'Assinatura',
    free_plan: 'Plano Gratuito',
    premium_plan: 'Plano Premium',
    upgrade_premium: 'Atualizar para Premium',
    cancel_subscription: 'Cancelar Assinatura',
    language_settings: 'Idioma',
    logout: 'Sair',
    statistics: 'Estatísticas',
    best_score: 'Melhor pontuação',
    
    // Categories
    category_resuscitation: 'Ressuscitação',
    category_triage: 'Triagem',
    category_critical_care: 'Cuidados Críticos',
    category_neurology: 'Neurologia',
    category_trauma: 'Trauma',
    category_cardiology: 'Cardiologia',
    category_airway: 'Via Aérea',
    
    // Errors
    error: 'Erro',
    try_again: 'Tentar novamente',
    loading: 'Carregando...',
  }
};

export type TranslationKey = keyof typeof translations.es;

export function t(key: TranslationKey, lang: string = 'es'): string {
  const langTranslations = translations[lang as 'es' | 'pt'] || translations.es;
  return langTranslations[key] || key;
}
