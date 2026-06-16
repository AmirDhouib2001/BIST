// Realistic arXiv-style corpus for the research console prototype.
// Each paper: arxivId, title, authors[], date (ISO), category, abstract, tldr (short LLM summary), keywords[]
window.CORPUS = [
  {
    arxivId: "2405.14732",
    title: "Scaling Laws for Reward Model Overoptimization in Direct Alignment Algorithms",
    authors: ["R. Rafailov", "Y. Chittepu", "R. Park", "C. Finn"],
    date: "2024-05-23",
    category: "cs.LG",
    abstract: "Direct alignment algorithms such as DPO have emerged as alternatives to classical RLHF pipelines. We study how these methods degrade as optimization pressure increases, characterizing an overoptimization regime where validation reward collapses while training reward continues to climb.",
    tldr: "Shows that DPO-style methods suffer their own form of reward hacking, and proposes a scaling-law view to predict when alignment quality starts to collapse.",
    keywords: ["llm", "alignment", "rlhf", "dpo", "reward model", "language model", "machine learning", "fine-tuning", "preference"]
  },
  {
    arxivId: "2403.09611",
    title: "MM1: Methods, Analysis & Insights from Multimodal LLM Pre-training",
    authors: ["B. McKinzie", "Z. Gan", "J. Fauconnier", "S. Dodge"],
    date: "2024-03-14",
    category: "cs.CV",
    abstract: "We build performant multimodal large language models and conduct a careful ablation of image encoders, the vision-language connector, and pre-training data mixtures. We find that the choice of image resolution and the caption-to-interleaved data ratio dominate downstream performance.",
    tldr: "A recipe paper for multimodal LLMs: data mixture and image resolution matter more than connector architecture for few-shot performance.",
    keywords: ["multimodal", "llm", "vision language", "pre-training", "computer vision", "image", "deep learning", "foundation model"]
  },
  {
    arxivId: "2310.06825",
    title: "Mistral 7B",
    authors: ["A. Q. Jiang", "A. Sablayrolles", "A. Mensch", "G. Lample"],
    date: "2023-10-10",
    category: "cs.CL",
    abstract: "We introduce a 7-billion-parameter language model engineered for both performance and efficiency. The model leverages grouped-query attention for faster inference and sliding-window attention to handle sequences of arbitrary length with reduced cost.",
    tldr: "A compact 7B model that outperforms larger baselines using grouped-query and sliding-window attention for cheap, long-context inference.",
    keywords: ["llm", "language model", "transformer", "attention", "efficiency", "nlp", "open source", "inference"]
  },
  {
    arxivId: "2312.00752",
    title: "Mamba: Linear-Time Sequence Modeling with Selective State Spaces",
    authors: ["A. Gu", "T. Dao"],
    date: "2023-12-01",
    category: "cs.LG",
    abstract: "We propose a selective state space model that lets parameters depend on the input, allowing the model to selectively propagate or forget information along the sequence. The architecture scales linearly in sequence length and matches Transformers on language modeling.",
    tldr: "A state-space architecture that rivals Transformers while scaling linearly in sequence length, enabling much longer contexts.",
    keywords: ["state space", "sequence modeling", "transformer", "attention", "long context", "deep learning", "language model", "efficiency"]
  },
  {
    arxivId: "2307.09288",
    title: "Llama 2: Open Foundation and Fine-Tuned Chat Models",
    authors: ["H. Touvron", "L. Martin", "K. Stone", "P. Albert"],
    date: "2023-07-18",
    category: "cs.CL",
    abstract: "We release a collection of pretrained and fine-tuned large language models ranging from 7B to 70B parameters. Our fine-tuned chat models are optimized for dialogue using supervised fine-tuning and reinforcement learning from human feedback.",
    tldr: "An openly released family of 7B–70B chat models, detailing the SFT + RLHF pipeline and extensive safety evaluation.",
    keywords: ["llm", "language model", "rlhf", "chat", "fine-tuning", "open source", "nlp", "foundation model", "alignment"]
  },
  {
    arxivId: "2112.10752",
    title: "High-Resolution Image Synthesis with Latent Diffusion Models",
    authors: ["R. Rombach", "A. Blattmann", "D. Lorenz", "B. Ommer"],
    date: "2021-12-20",
    category: "cs.CV",
    abstract: "We apply diffusion models in the latent space of a pretrained autoencoder, dramatically reducing computational cost while retaining quality. Cross-attention layers turn the model into a flexible generator conditioned on text or bounding boxes.",
    tldr: "The latent-diffusion recipe behind Stable Diffusion: run the diffusion process in a compressed latent space for efficient high-res generation.",
    keywords: ["diffusion", "image generation", "generative", "computer vision", "text to image", "deep learning", "autoencoder"]
  },
  {
    arxivId: "2005.14165",
    title: "Language Models are Few-Shot Learners",
    authors: ["T. Brown", "B. Mann", "N. Ryder", "M. Subbiah"],
    date: "2020-05-28",
    category: "cs.CL",
    abstract: "We show that scaling up language models greatly improves task-agnostic, few-shot performance, sometimes reaching competitiveness with prior fine-tuning approaches. We train a 175-billion-parameter autoregressive model and evaluate it in the few-shot setting.",
    tldr: "The GPT-3 paper: demonstrates that sheer scale unlocks in-context few-shot learning without task-specific fine-tuning.",
    keywords: ["llm", "language model", "few-shot", "in-context learning", "scaling", "nlp", "transformer", "gpt"]
  },
  {
    arxivId: "1706.03762",
    title: "Attention Is All You Need",
    authors: ["A. Vaswani", "N. Shazeer", "N. Parmar", "J. Uszkoreit"],
    date: "2017-06-12",
    category: "cs.CL",
    abstract: "We propose the Transformer, a model architecture based solely on attention mechanisms, dispensing with recurrence and convolutions entirely. Experiments on machine translation show the model to be superior in quality while being more parallelizable.",
    tldr: "Introduces the Transformer — the attention-only architecture that became the backbone of modern NLP and beyond.",
    keywords: ["transformer", "attention", "nlp", "machine translation", "deep learning", "sequence modeling", "neural network"]
  },
  {
    arxivId: "2203.02155",
    title: "Training Language Models to Follow Instructions with Human Feedback",
    authors: ["L. Ouyang", "J. Wu", "X. Jiang", "D. Almeida"],
    date: "2022-03-04",
    category: "cs.CL",
    abstract: "We fine-tune language models with human feedback to align them with user intent across a wide range of tasks. The resulting models, trained with reinforcement learning from human feedback, are preferred to much larger models despite having fewer parameters.",
    tldr: "The InstructGPT paper: RLHF makes a 1.3B model preferred over a 175B base model, establishing the modern alignment recipe.",
    keywords: ["rlhf", "alignment", "instruction tuning", "llm", "language model", "human feedback", "reinforcement learning", "nlp"]
  },
  {
    arxivId: "2005.11401",
    title: "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
    authors: ["P. Lewis", "E. Perez", "A. Piktus", "F. Petroni"],
    date: "2020-05-22",
    category: "cs.CL",
    abstract: "We introduce retrieval-augmented generation, combining a parametric seq2seq model with a non-parametric memory accessed by a neural retriever. The approach sets new state of the art on open-domain question answering and produces more factual, specific responses.",
    tldr: "The original RAG paper: couple a retriever with a generator so the model grounds its answers in retrieved documents.",
    keywords: ["rag", "retrieval", "question answering", "nlp", "knowledge", "language model", "generation", "deep learning"]
  },
  {
    arxivId: "2201.11903",
    title: "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models",
    authors: ["J. Wei", "X. Wang", "D. Schuurmans", "M. Bosma"],
    date: "2022-01-28",
    category: "cs.CL",
    abstract: "We explore how generating a chain of thought, a series of intermediate reasoning steps, significantly improves the ability of large language models to perform complex reasoning. The approach emerges naturally in sufficiently large models.",
    tldr: "Prompting models to 'think step by step' unlocks multi-step arithmetic and symbolic reasoning at scale.",
    keywords: ["llm", "reasoning", "prompting", "chain of thought", "language model", "nlp", "in-context learning"]
  },
  {
    arxivId: "2304.02643",
    title: "Segment Anything",
    authors: ["A. Kirillov", "E. Mintun", "N. Ravi", "H. Mao"],
    date: "2023-04-05",
    category: "cs.CV",
    abstract: "We build the largest segmentation dataset to date and train a promptable segmentation model. The model is designed to be zero-shot transferable to new image distributions and tasks via prompt engineering, rivaling fully supervised results.",
    tldr: "A promptable, zero-shot segmentation foundation model (SAM) trained on a billion-mask dataset.",
    keywords: ["segmentation", "computer vision", "foundation model", "zero-shot", "image", "deep learning", "promptable"]
  },
  {
    arxivId: "1512.03385",
    title: "Deep Residual Learning for Image Recognition",
    authors: ["K. He", "X. Zhang", "S. Ren", "J. Sun"],
    date: "2015-12-10",
    category: "cs.CV",
    abstract: "We present a residual learning framework to ease the training of networks substantially deeper than those used previously. We reformulate layers as learning residual functions with reference to layer inputs, enabling networks of over a hundred layers.",
    tldr: "Introduces ResNet and skip connections, making it possible to train very deep convolutional networks reliably.",
    keywords: ["resnet", "computer vision", "image recognition", "deep learning", "convolutional", "neural network", "classification"]
  },
  {
    arxivId: "2010.11929",
    title: "An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale",
    authors: ["A. Dosovitskiy", "L. Beyer", "A. Kolesnikov", "D. Weissenborn"],
    date: "2020-10-22",
    category: "cs.CV",
    abstract: "We show that a pure Transformer applied directly to sequences of image patches can perform very well on image classification. When pre-trained on large datasets, the Vision Transformer attains excellent results compared to convolutional networks.",
    tldr: "The Vision Transformer (ViT): treat image patches as tokens and a plain Transformer matches CNNs given enough data.",
    keywords: ["vision transformer", "vit", "computer vision", "image classification", "transformer", "deep learning", "attention"]
  },
  {
    arxivId: "2403.03206",
    title: "Scaling Rectified Flow Transformers for High-Resolution Image Synthesis",
    authors: ["P. Esser", "S. Kulal", "A. Blattmann", "R. Entezari"],
    date: "2024-03-05",
    category: "cs.CV",
    abstract: "We analyze rectified flow models and introduce a novel transformer-based architecture for text-to-image generation that uses separate weights for the two modalities. Our improved sampling and architecture scale predictably to high resolutions.",
    tldr: "The Stable Diffusion 3 paper: rectified-flow training plus a dual-stream transformer for state-of-the-art text-to-image.",
    keywords: ["diffusion", "rectified flow", "text to image", "image generation", "transformer", "generative", "computer vision"]
  },
  {
    arxivId: "1312.5602",
    title: "Playing Atari with Deep Reinforcement Learning",
    authors: ["V. Mnih", "K. Kavukcuoglu", "D. Silver", "A. Graves"],
    date: "2013-12-19",
    category: "cs.LG",
    abstract: "We present the first deep learning model to successfully learn control policies directly from high-dimensional sensory input using reinforcement learning. The model is a convolutional network trained with a variant of Q-learning on raw pixels.",
    tldr: "The DQN paper: deep Q-learning learns to play Atari games directly from pixels, launching modern deep RL.",
    keywords: ["reinforcement learning", "deep learning", "q-learning", "atari", "control", "neural network", "agent"]
  },
  {
    arxivId: "1707.06347",
    title: "Proximal Policy Optimization Algorithms",
    authors: ["J. Schulman", "F. Wolski", "P. Dhariwal", "A. Radford"],
    date: "2017-07-20",
    category: "cs.LG",
    abstract: "We propose a family of policy gradient methods that alternate between sampling data and optimizing a clipped surrogate objective. PPO is simpler to implement and tune than trust-region methods while achieving comparable or better performance.",
    tldr: "PPO: a stable, easy-to-tune policy-gradient algorithm that became the default for deep RL and RLHF.",
    keywords: ["reinforcement learning", "policy gradient", "ppo", "optimization", "deep learning", "agent", "rlhf"]
  },
  {
    arxivId: "1810.04805",
    title: "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
    authors: ["J. Devlin", "M.-W. Chang", "K. Lee", "K. Toutanova"],
    date: "2018-10-11",
    category: "cs.CL",
    abstract: "We introduce a language representation model designed to pretrain deep bidirectional representations from unlabeled text by jointly conditioning on both left and right context. The model obtains state-of-the-art results across eleven NLP tasks.",
    tldr: "BERT: masked-language-model pretraining yields bidirectional representations that transfer across NLP tasks.",
    keywords: ["bert", "nlp", "transformer", "pre-training", "language understanding", "deep learning", "masked language model"]
  },
  {
    arxivId: "2106.09685",
    title: "LoRA: Low-Rank Adaptation of Large Language Models",
    authors: ["E. Hu", "Y. Shen", "P. Wallis", "Z. Allen-Zhu"],
    date: "2021-06-17",
    category: "cs.CL",
    abstract: "We propose freezing the pretrained model weights and injecting trainable rank-decomposition matrices into each layer, greatly reducing the number of trainable parameters for downstream tasks. The method matches full fine-tuning quality at a fraction of the cost.",
    tldr: "LoRA: adapt huge models by training tiny low-rank matrices, slashing fine-tuning memory and storage costs.",
    keywords: ["lora", "fine-tuning", "llm", "parameter efficient", "language model", "adaptation", "deep learning"]
  },
  {
    arxivId: "2302.13971",
    title: "LLaMA: Open and Efficient Foundation Language Models",
    authors: ["H. Touvron", "T. Lavril", "G. Izacard", "X. Martinet"],
    date: "2023-02-27",
    category: "cs.CL",
    abstract: "We introduce a collection of foundation language models ranging from 7B to 65B parameters trained on trillions of tokens using only publicly available datasets. We show that it is possible to train state-of-the-art models without proprietary data.",
    tldr: "LLaMA: competitive foundation models trained purely on public data, catalyzing the open-LLM ecosystem.",
    keywords: ["llm", "language model", "foundation model", "open source", "efficiency", "nlp", "scaling"]
  },
  {
    arxivId: "2006.11239",
    title: "Denoising Diffusion Probabilistic Models",
    authors: ["J. Ho", "A. Jain", "P. Abbeel"],
    date: "2020-06-19",
    category: "cs.LG",
    abstract: "We present high-quality image synthesis results using diffusion probabilistic models, a class of latent variable models inspired by nonequilibrium thermodynamics. We establish a connection between diffusion models and denoising score matching.",
    tldr: "DDPM: the foundational modern diffusion framework, framing generation as iterative denoising.",
    keywords: ["diffusion", "generative", "image generation", "deep learning", "denoising", "probabilistic", "computer vision"]
  },
  {
    arxivId: "1810.00826",
    title: "How Powerful are Graph Neural Networks?",
    authors: ["K. Xu", "W. Hu", "J. Leskovec", "S. Jegelka"],
    date: "2018-10-01",
    category: "cs.LG",
    abstract: "We characterize the discriminative power of popular graph neural network variants and show they are at most as powerful as the Weisfeiler-Lehman test. We then design a simple architecture that is provably the most expressive among the class of GNNs.",
    tldr: "Analyzes GNN expressivity via the WL test and introduces the maximally expressive GIN architecture.",
    keywords: ["graph neural network", "gnn", "deep learning", "graph", "expressivity", "representation learning"]
  },
  {
    arxivId: "1711.05101",
    title: "Decoupled Weight Decay Regularization",
    authors: ["I. Loshchilov", "F. Hutter"],
    date: "2017-11-14",
    category: "cs.LG",
    abstract: "We show that the common implementation of weight decay in adaptive gradient methods is inequivalent to L2 regularization and propose decoupling weight decay from the gradient update. The resulting optimizer substantially improves generalization.",
    tldr: "AdamW: decoupling weight decay from the gradient step fixes Adam's regularization and improves generalization.",
    keywords: ["optimization", "adamw", "weight decay", "regularization", "deep learning", "training", "generalization"]
  },
  {
    arxivId: "2401.04088",
    title: "Mixtral of Experts",
    authors: ["A. Q. Jiang", "A. Sablayrolles", "A. Roux", "A. Mensch"],
    date: "2024-01-08",
    category: "cs.LG",
    abstract: "We introduce a sparse mixture-of-experts language model where each layer routes tokens to two of eight expert networks. The model uses a fraction of its parameters per token, delivering the quality of a much larger dense model at lower inference cost.",
    tldr: "Mixtral: a sparse MoE model that activates only 2 of 8 experts per token for big-model quality at small-model cost.",
    keywords: ["mixture of experts", "moe", "llm", "language model", "sparse", "efficiency", "transformer", "inference"]
  },
  {
    arxivId: "2305.18290",
    title: "Direct Preference Optimization: Your Language Model is Secretly a Reward Model",
    authors: ["R. Rafailov", "A. Sharma", "E. Mitchell", "S. Ermon"],
    date: "2023-05-29",
    category: "cs.LG",
    abstract: "We show that the RLHF objective can be optimized exactly with a simple classification loss, eliminating the need to fit a reward model or sample from the policy during training. The resulting method is stable, performant, and computationally lightweight.",
    tldr: "DPO: align language models directly from preference data with a simple loss, skipping the reward model and RL loop.",
    keywords: ["dpo", "alignment", "rlhf", "preference", "llm", "language model", "fine-tuning", "reinforcement learning"]
  },
  {
    arxivId: "2310.11453",
    title: "BitNet: Scaling 1-bit Transformers for Large Language Models",
    authors: ["H. Wang", "S. Ma", "L. Dong", "S. Huang"],
    date: "2023-10-17",
    category: "cs.CL",
    abstract: "We introduce a 1-bit Transformer architecture that trains quantized weights from scratch. The approach achieves competitive performance while substantially reducing memory footprint and energy consumption compared to full-precision baselines.",
    tldr: "BitNet: train Transformers with 1-bit weights from scratch for dramatic memory and energy savings.",
    keywords: ["quantization", "1-bit", "efficiency", "llm", "transformer", "language model", "compression", "deep learning"]
  },
  {
    arxivId: "2207.12598",
    title: "Classifier-Free Diffusion Guidance",
    authors: ["J. Ho", "T. Salimans"],
    date: "2022-07-26",
    category: "cs.LG",
    abstract: "We show that guidance can be performed by a pure generative model without a classifier by jointly training conditional and unconditional diffusion models and combining their score estimates. This trades off sample quality and diversity at inference.",
    tldr: "Classifier-free guidance: steer diffusion samples toward a condition without a separate classifier, controlling quality vs diversity.",
    keywords: ["diffusion", "guidance", "generative", "image generation", "deep learning", "conditional", "sampling"]
  },
  {
    arxivId: "2303.08774",
    title: "GPT-4 Technical Report",
    authors: ["OpenAI"],
    date: "2023-03-15",
    category: "cs.CL",
    abstract: "We report the development of a large-scale, multimodal model that accepts image and text inputs and produces text outputs. The model exhibits human-level performance on various professional and academic benchmarks, including a simulated bar exam.",
    tldr: "The GPT-4 report: a multimodal model with human-level results on many professional exams; methods kept proprietary.",
    keywords: ["gpt-4", "llm", "multimodal", "language model", "benchmark", "nlp", "foundation model"]
  },
  {
    arxivId: "2108.07258",
    title: "On the Opportunities and Risks of Foundation Models",
    authors: ["R. Bommasani", "D. Hudson", "E. Adeli", "R. Altman"],
    date: "2021-08-16",
    category: "cs.LG",
    abstract: "We provide a thorough account of the opportunities and risks of foundation models, models trained on broad data at scale and adaptable to a wide range of downstream tasks. We discuss their capabilities, technical principles, applications, and societal impact.",
    tldr: "A sweeping survey coining 'foundation models' and mapping their capabilities, risks, and societal stakes.",
    keywords: ["foundation model", "survey", "machine learning", "ethics", "risks", "deep learning", "language model"]
  },
  {
    arxivId: "2402.17764",
    title: "The Era of 1-bit LLMs: All Large Language Models are in 1.58 Bits",
    authors: ["S. Ma", "H. Wang", "L. Ma", "L. Wang"],
    date: "2024-02-27",
    category: "cs.CL",
    abstract: "We introduce a 1-bit LLM variant where every parameter is ternary. The model matches full-precision Transformers in perplexity and end-task performance while being far more cost-effective in latency, memory, throughput, and energy.",
    tldr: "BitNet b1.58: ternary-weight LLMs that match full-precision quality with a fraction of the compute footprint.",
    keywords: ["quantization", "1-bit", "llm", "efficiency", "language model", "compression", "transformer", "inference"]
  },
  {
    arxivId: "1602.05629",
    title: "Communication-Efficient Learning of Deep Networks from Decentralized Data",
    authors: ["B. McMahan", "E. Moore", "D. Ramage", "S. Hampson"],
    date: "2016-02-17",
    category: "cs.LG",
    abstract: "We present a practical method for the federated learning of deep networks based on iterative model averaging across clients that keep their data local. The approach is robust to unbalanced and non-IID data distributions across devices.",
    tldr: "The FedAvg paper that founded federated learning: train shared models without centralizing user data.",
    keywords: ["federated learning", "privacy", "distributed", "deep learning", "fedavg", "decentralized", "optimization"]
  },
  {
    arxivId: "2212.04356",
    title: "Robust Speech Recognition via Large-Scale Weak Supervision",
    authors: ["A. Radford", "J. W. Kim", "T. Xu", "G. Brockman"],
    date: "2022-12-06",
    category: "eess.AS",
    abstract: "We study the capabilities of speech processing systems trained to predict large amounts of transcripts of audio collected from the web. Scaled to 680,000 hours of multilingual supervision, the models transfer zero-shot without fine-tuning.",
    tldr: "Whisper: large-scale weakly-supervised training yields robust, zero-shot multilingual speech recognition.",
    keywords: ["speech recognition", "whisper", "audio", "weak supervision", "multilingual", "deep learning", "zero-shot"]
  },
  {
    arxivId: "2009.03393",
    title: "Quantum Machine Learning with Variational Circuits for Classification",
    authors: ["M. Schuld", "N. Killoran", "A. Pérez-Salinas"],
    date: "2020-09-07",
    category: "quant-ph",
    abstract: "We investigate parameterized quantum circuits as trainable classifiers and analyze their expressivity through the lens of Fourier series. We discuss the implications for the design of quantum feature maps and the trainability of variational models.",
    tldr: "Frames variational quantum classifiers as Fourier models, clarifying what quantum circuits can and cannot learn.",
    keywords: ["quantum computing", "quantum machine learning", "variational circuit", "classification", "machine learning", "physics"]
  },
  {
    arxivId: "2310.16944",
    title: "Zephyr: Direct Distillation of LM Alignment",
    authors: ["L. Tunstall", "E. Beeching", "N. Lambert", "N. Rajani"],
    date: "2023-10-25",
    category: "cs.LG",
    abstract: "We aim to produce a smaller language model aligned to user intent through distilled direct preference optimization using AI feedback. The approach requires no human annotation and yields a chat model competitive with much larger systems.",
    tldr: "Zephyr: align a small chat model cheaply via distilled DPO on AI-generated preferences, no human labels needed.",
    keywords: ["alignment", "distillation", "dpo", "llm", "ai feedback", "language model", "fine-tuning", "chat"]
  },
  {
    arxivId: "2305.10601",
    title: "Tree of Thoughts: Deliberate Problem Solving with Large Language Models",
    authors: ["S. Yao", "D. Yu", "J. Zhao", "I. Shafran"],
    date: "2023-05-17",
    category: "cs.CL",
    abstract: "We introduce a framework that generalizes chain-of-thought prompting by exploring multiple reasoning paths over a tree of intermediate thoughts. The model evaluates its own progress and uses search to backtrack, improving performance on hard tasks.",
    tldr: "Tree of Thoughts: let the model branch, self-evaluate, and backtrack over reasoning paths to solve harder problems.",
    keywords: ["reasoning", "llm", "prompting", "search", "tree of thoughts", "language model", "planning", "nlp"]
  },
  {
    arxivId: "2104.08691",
    title: "The Power of Scale for Parameter-Efficient Prompt Tuning",
    authors: ["B. Lester", "R. Al-Rfou", "N. Constant"],
    date: "2021-04-18",
    category: "cs.CL",
    abstract: "We explore prompt tuning, a simple mechanism for learning soft prompts to condition frozen language models. As models grow to billions of parameters, prompt tuning closes the gap with full fine-tuning while updating far fewer parameters.",
    tldr: "Prompt tuning: learn a small set of soft-prompt vectors instead of fine-tuning the whole model — and it scales.",
    keywords: ["prompt tuning", "parameter efficient", "fine-tuning", "llm", "language model", "nlp", "adaptation"]
  }
];
