# Sentence roles: error analysis, SciBERT with context (position + neighbours)

Deduplicated CSAbstruct test set: 220 errors of 1135 sentences (error rate 0.194). Every error is categorised by rules (`roles_errors.py`).

| Category | Errors | Share |
| --- | --- | --- |
| no cue | 107 | 0.49 |
| cue ignored | 29 | 0.13 |
| misleading cue | 27 | 0.12 |
| competing cues | 25 | 0.11 |
| other cue | 24 | 0.11 |
| 'other' boundary | 8 | 0.04 |

## Most frequent confusions (gold -> predicted)

| Confusion | Errors |
| --- | --- |
| method -> result | 43 |
| method -> objective | 28 |
| objective -> method | 23 |
| background -> method | 23 |
| objective -> background | 23 |
| method -> background | 20 |
| background -> result | 16 |
| result -> method | 12 |

## Where the errors are

| Position in the abstract | Errors / sentences | Error rate |
| --- | --- | --- |
| first third | 48 / 379 | 0.127 |
| middle third | 86 / 388 | 0.222 |
| last third | 86 / 368 | 0.234 |

| Sentence length | Errors / sentences | Error rate |
| --- | --- | --- |
| short (<15 words) | 39 / 220 | 0.177 |
| medium | 160 / 819 | 0.195 |
| long (>35 words) | 21 / 96 | 0.219 |

## Sample for a human check (`reports/roles_errors_ctx.csv`, 40 errors)

| # | Sentence | Gold | Predicted | Rule category |
| --- | --- | --- | --- | --- |
| 1 | We report results with state-of-the-art exact and heuristic methods. | method | result | misleading cue |
| 2 | What is the best holiday for me and my family? | other | background | 'other' boundary |
| 3 | The effective local truncation error is shown to be less than for higher-order one-sided finite-difference approximations but the solutions … | background | method | other cue |
| 4 | In this paper, we propose some vital modifications to the standard k-means algorithm such that it can incorporate size constraints for each … | method | objective | misleading cue |
| 5 | Here we investigate a solution how to incorporate complementary depth information into a semantic segmentation framework by making use of co… | method | objective | misleading cue |
| 6 | In our comparison we introduce for the first time a new analytical tool for niching analysis, and in particular the early niching formation … | result | method | other cue |
| 7 | In this paper, we present a framework for analyzing the issues in selecting views to materialize so as to achieve the best combination of go… | background | objective | competing cues |
| 8 | To reuse such tables, appropriate methods need to b e develop, which capture the structure and the content information. | objective | background | no cue |
| 9 | 1 This paper describes a decentralized peer-to-peer model for building a Web crawler. | objective | background | cue ignored |
| 10 | We present a fast algorithm for computing approximate quantiles in high speed data streams with deterministic error bounds. | objective | background | cue ignored |
| 11 | In this paper, we propose a simple and scalable detection algorithm that improves mean average precision (mAP) by more than 50 percent relat… | objective | method | competing cues |
| 12 | Our CIFAR-10 model achieves a test error rate of 3.84, which is only 0.1 percent worse and 1.2x faster than the current state-of-the-art mod… | method | result | misleading cue |
| 13 | These behavioral and roadway accident patterns can be useful to develop traffic safety control policies. | background | method | no cue |
| 14 | We showed that combining GGA pseudo-potential with TB09 functionals would improve greatly the band gaps compared with the GGA calculations. | result | method | cue ignored |
| 15 | Focusing on logistic regression, we show that using L1 regularization of the parameters, the sample complexity (i.e., the number of training… | background | method | other cue |
| 16 | In this paper, we have surveyed these challenges and corresponding solutions in a brief manner. | result | objective | misleading cue |
| 17 | Therefore, it is crucial to remove the noise and outliers from the point cloud while preserving the features, in particular, its fine detail… | method | background | no cue |
| 18 | We establish novel results about the dynamics of stable nonlinear oscillators in the presence of perturbations, both deterministic and rando… | objective | result | no cue |
| 19 | In order to improve the estimation of the logistic model parameters under multicollinearity and to reduce the dimension of the problem with … | objective | method | other cue |
| 20 | This paper presents a new method for detecting and recognizing text in complex images and video frames. | objective | background | cue ignored |
| 21 | In this paper, we design a parallel implementation of Single-linkage Hierarchical Clustering by formulating it as a Minimum Spanning Tree pr… | method | objective | competing cues |
| 22 | Later chapters go into sorting, searching and graphing algorithms, the string-matching algorithms, and the Schonhage-Strassen integer-multip… | background | method | no cue |
| 23 | However, we also present a factorial respecification that satisfies more recent model fit thresholds. | result | method | no cue |
| 24 | Models trained only with supervised learning often exhibit “exposure bias” – they assume ground truth is provided at each step during traini… | method | background | no cue |
| 25 | In this paper, we implemented parallelization of the auto-associative neural network in the hybrid architecture. | method | result | competing cues |
| 26 | In this paper we present a generic optimization criterion BPR-Opt for personalized ranking that is the maximum posterior estimator derived f… | objective | method | cue ignored |
| 27 | A search of the current human–computer interaction (HCI) literature, however, will reveal that the Hick-Hyman Law failed to gain momentum in… | background | method | no cue |
| 28 | While each of the two MOEA/D methods works well on different classes of problems, the proposed NSGA-III is found to produce satisfactory res… | method | result | other cue |
| 29 | Our algorithm can be deployed easily in Amazon's cloud environment. | method | result | no cue |
| 30 | We use attachment theory to examine the link between Facebook users' relational orientation (in terms of attachment styles: anxiety and avoi… | background | objective | other cue |
| 31 | The paper then considers management perspectives and the role of maturity models in enhancing and structuring the adoption of data analytics… | method | objective | no cue |
| 32 | For this purpose, data mining methods have been suggested in many previous works. | method | background | no cue |
| 33 | We show that, on a subset of the largest known neural network layers, it is possible to achieve a speedup of 450.65x over a GPU, and reduce … | method | result | misleading cue |
| 34 | This paper presents a simple end-to-end model for speech recognition, combining a convolutional network based acoustic model and a graph dec… | objective | background | cue ignored |
| 35 | The all-digital PLL design inherits the frequency response and stability characteristics of the analog prototype PLL | result | method | no cue |
| 36 | In order to overcome the difficulty to directly learn the distribution of high-dimensional image data, we divide the task into initializatio… | objective | method | no cue |
| 37 | We first classify deep multimodal learning architectures and then discuss methods to fuse learned multimodal representations in deep-learnin… | objective | method | no cue |
| 38 | As compared to control subjects, phobics showed greater responses to spider vs. control videos in the insula and anterior cingulate cortex (… | method | result | no cue |
| 39 | The main contribution of this paper is an approach for introducing additional context into state-of-the-art general object detection. | background | objective | competing cues |
| 40 | It introduces the basic data structures and programming techniques often used in efficient algorithms. | background | method | no cue |

Reading: 'no cue' errors are the price of classifying each sentence alone (the published 83.1 reads the whole abstract); they concentrate where the position says more than the words.
