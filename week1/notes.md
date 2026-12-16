# Week 1 - Day 1: How the Models Work

## Definitions

### Token: It is a unit of data given as input that the machine uses to process information and it gives data in it's outputs as tokens as well

### Context Window: Maximum amount of information an agent can process in a single chat

### System Prompt: It is an instruction/set of instructions that dictates the AI's outputs- the constraints, the format, how long it is etc. 

### Hallucination: When an AI confidently generates false information and presents them as accurate.

### Knowledge Cutoff The point/date up to which the data is that was used to train an AI model. 

## Practical Experiments

### Experiment 1: Web Search Disabled vs Enabled

I gave the same prompt with 2 different instructions to claude- 

Use web search to identify the five most significant
developments in artificial intelligence between
30 November and 6 December 2026. Provide sources for each development.

Without web search: Claude acknowledged its knowledge cutoff and inability to provide recent information. It avoided fabricating events and explicitly admitted its limitations.

With web search: Claude provided recent developments with citations but relied on search excerpts rather than full articles with some articles being hidden behind subscriptions and paywalls. Several claims remained unverified, demonstrating the importance of independent verification.

### Experiment 2: Long Document Retrieval



## Key Takeaways