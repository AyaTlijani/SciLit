# Sentence roles: error analysis, SciBERT (saved model)

Deduplicated CSAbstruct test set: 288 errors of 1135 sentences (error rate 0.254). Every error is categorised by rules (`roles_errors.py`).

| Category | Errors | Share |
| --- | --- | --- |
| no cue | 156 | 0.54 |
| misleading cue | 50 | 0.17 |
| cue ignored | 30 | 0.10 |
| other cue | 23 | 0.08 |
| competing cues | 18 | 0.06 |
| 'other' boundary | 11 | 0.04 |

## Most frequent confusions (gold -> predicted)

| Confusion | Errors |
| --- | --- |
| background -> method | 50 |
| method -> result | 46 |
| background -> result | 31 |
| method -> background | 28 |
| method -> objective | 26 |
| objective -> method | 22 |
| objective -> background | 21 |
| result -> method | 21 |

## Where the errors are

| Position in the abstract | Errors / sentences | Error rate |
| --- | --- | --- |
| first third | 76 / 379 | 0.201 |
| middle third | 120 / 388 | 0.309 |
| last third | 92 / 368 | 0.25 |

| Sentence length | Errors / sentences | Error rate |
| --- | --- | --- |
| short (<15 words) | 56 / 220 | 0.255 |
| medium | 203 / 819 | 0.248 |
| long (>35 words) | 29 / 96 | 0.302 |

## Sample for a human check (`reports/roles_errors.csv`, 40 errors)

| # | Sentence | Gold | Predicted | Rule category |
| --- | --- | --- | --- | --- |
| 1 | Stateof-the-art methods rely on hand-crafted templates with limited coverage. | background | method | no cue |
| 2 | The value of this module is demonstrated using an easy to follow example. | method | result | no cue |
| 3 | The contribution of the research presented in this paper is twofold: first, we characterize the bandwidth consumption of a widely deployed D… | objective | result | cue ignored |
| 4 | We propose leveraging the pre-established trust formed through friend relationships within a Social network to form a dynamic“Social Cloud”,… | method | objective | misleading cue |
| 5 | Finally, the document layout hierarchy is produced from these extracted entities. | result | method | no cue |
| 6 | To this end, we propose a learning-based approach to generate visually coherent completion given a high-resolution image with missing compon… | objective | method | cue ignored |
| 7 | Further research was suggested and recommended, among other things, replications with different samples. | background | result | no cue |
| 8 | This paper presents a simple end-to-end model for speech recognition, combining a convolutional network based acoustic model and a graph dec… | objective | background | cue ignored |
| 9 | In this paper we propose DeepAR, a methodology for producing accurate probabilistic forecasts, based on training an auto-regressive recurren… | method | objective | competing cues |
| 10 | The recent progress from vectors towards supervectors opens up a new area of exploration and represents a technology trend. | method | background | no cue |
| 11 | In this paper, we provide a comprehensive survey on deep FER, including datasets and algorithms that provide insights into these intrinsic p… | objective | method | cue ignored |
| 12 | In this paper, we introduce a framework to describe the areas of physical and virtual synergy in click and mortar enterprises, the managemen… | background | method | competing cues |
| 13 | For example, “powerful,” “strong” and “Paris” are equally distant. | background | result | no cue |
| 14 | In this paper, we describe the development and validation of an online gaming motivations scale based on a 3-factor model. | background | objective | competing cues |
| 15 | He is currently a Usability Engineer at Microsoft Corporation. | other | background | 'other' boundary |
| 16 | This is mainly due to the reason that CNN have capability to extract high level feature representations that represents the abstract form of… | result | method | no cue |
| 17 | We find that superimposing CobiT's conceptual model onto audit relevant assessments made by a panel of highly experienced IT auditors confir… | background | result | misleading cue |
| 18 | 0: Typically, COTS undergo frequent upgrades. | background | method | no cue |
| 19 | On the Penn Treebank dataset, our model can compose a novel recurrent cell that outperforms the widely-used LSTM cell, and other state-of-th… | method | result | competing cues |
| 20 | However, old business models could hardly fit for the E-business on the IoT. In this article, we 1) propose an IoT E-business model, which i… | background | method | misleading cue |
| 21 | A generic measure based on this construct can support the design of such systems. | background | result | other cue |
| 22 | In our results, we will show that all edge paradigms should consider the advances in other paradigms. | objective | result | no cue |
| 23 | We use attachment theory to examine the link between Facebook users' relational orientation (in terms of attachment styles: anxiety and avoi… | background | method | misleading cue |
| 24 | These properties make them well suited to sequence labelling, where input sequences are transcribed with streams of labels. | background | result | no cue |
| 25 | If optimized jointly, these parameters can result in significant improvements. | background | result | misleading cue |
| 26 | This paper gives an overview of automatic speaker recognition technology, with an emphasis on text-independent recognition. | background | objective | misleading cue |
| 27 | 5: In this paper, we present a fast order-preserving pattern matching algorithm, which uses specialized word-size packed string matching ins… | method | objective | competing cues |
| 28 | As this task can be seen as an optimization problem, the combinatorial growth of the possible solutions may be in-viable for a exhaustive se… | objective | result | no cue |
| 29 | We first classify deep multimodal learning architectures and then discuss methods to fuse learned multimodal representations in deep-learnin… | objective | method | no cue |
| 30 | This combined approach represents a computationally efficient alternative to previously studied policy learning methods that often require s… | method | result | no cue |
| 31 | In this paper, we present the LogCluster algorithm which implements data clustering and line pattern mining for textual event logs. | result | objective | misleading cue |
| 32 | Finally, the performance of the proposed principal component logistic regression model is analyzed by developing a simulation study where di… | method | result | no cue |
| 33 | We believe that combining trust relationships with suitable incentive mechanisms (through financial payments or bartering) could provide muc… | method | result | no cue |
| 34 | We further show that Spark is a natural fit for the parallelization of single-linkage clustering algorithm due to its natural expression of … | method | result | no cue |
| 35 | We report results with state-of-the-art exact and heuristic methods. | method | result | misleading cue |
| 36 | For this purpose, an exploratory survey for the health care sector is presented. | method | objective | no cue |
| 37 | 315–352 Copyright © 2005, Lawrence Erlbaum Associates, Inc. Steven Seow recently earned his Ph.D. in Experimental Psychology at Brown Univer… | other | background | 'other' boundary |
| 38 | In this paper, we propose a new algorithm that combines both approaches through a model of semantic attention. | objective | method | cue ignored |
| 39 | These techniques, although working well, fail to explicitly exploit the label dependencies in an image. | method | background | no cue |
| 40 | In MOGs, rich social relationships emerge and can be used to improve gaming services such as match recommendation and game population retent… | background | result | misleading cue |

Reading: 'no cue' errors are the price of classifying each sentence alone (the published 83.1 reads the whole abstract); they concentrate where the position says more than the words.
