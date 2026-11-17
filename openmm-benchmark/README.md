### OpenMM multi-GPU MPS benchmarking

Following: https://developer.nvidia.com/blog/maximizing-openmm-molecular-dynamics-throughput-with-nvidia-multi-process-service/

* enabled MPS: nvidia-cuda-mps-control -d
* then exported CUDA_VISIBLE_DEVICES=0 to use the same GPU
* testing on PANUM L40S
* can later disable MPS: echo quit | nvidia-cuda-mps-control

* n02_mps: initial tests using MPS on L40S PANUM node 2
* n05_nmps, n10_nmps: testing on nodes 5 and 10 without mps
